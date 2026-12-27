"""`parts <unit> --draft-walk`: draft drawings for the eight frames of `humanoid_walk`.

The drafts are made from the unit's own legs layer: its two legs are split, each row is moved sideways by whole
cells to follow the pose, and the boot is kept in one piece. They are written as ordinary swap files, to be
corrected by hand like any other part file; nothing here runs during a build.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .assemble import _components, resolve_action, total_offsets
from .common import TRANSPARENT, Context, SpriteError, Unit, drawn_height, grid_bytes, json_bytes, opaque, read_json, write_new
from .parts import Art, load_art, rig_for

TEMPLATE = "humanoid_walk"
FRAMES = 8
# One leg's cycle, in art px for an 80 px figure, starting as its heel touches down (the near leg on frame 0, the
# far leg on frame 4). On the ground (the first four) the foot goes back by the same step every frame.
STEP = 5
SWING = (-9, -5, 1, 7)                # ankle from the middle of the hips on the last four frames
LIFT = (0, 0, 0, 0, 0, 2, 3, 2)       # whole boot above the ground
KNEE = (0, 1, 0, 0, 1, 3, 3, 1)       # knee ahead of the line from hip to ankle
TILT = (-1, 0, 0, 1, 3, 3, 0, -1)     # heel above the toe (negative: toe above the heel)
HIP = 2                               # each hip from the middle, the near one to the back
ROBE_STEP = 3                         # under a robe the feet only show below the hem
SWAY = (1, 1, 0, -1, -1, -1, 0, 1)    # a hem, moved as one piece


@dataclass
class Leg:
    cells: np.ndarray
    top: int
    ankle: int          # last row that bends with the leg; the boot is below
    sole: int
    centre: np.ndarray  # smoothed middle of each row


def _round(v: float) -> int:
    return int(np.floor(v + 0.5))


def _oklab(rgb) -> np.ndarray:
    c = np.asarray(rgb, float) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    lms = np.cbrt(np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                            [0.0883024619, 0.2817188376, 0.6299787005]]) @ c)
    return np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                     [0.0259040371, 0.7827717662, -0.8086757660]]) @ lms


def far_shades(palette: dict) -> dict[str, str]:
    """Each colour's shade for the far leg: a darker palette colour of the same hue, or itself if there is none."""
    lab = {s: _oklab(rgb) for s, rgb in palette.items()}
    shades = {}
    for s, c in lab.items():
        best = (0.12, s)              # nothing close enough: the colour stays
        for t, d in lab.items():
            darker, hue = c[0] - d[0], float(np.hypot(*(d[1:] - 0.85 * c[1:])))
            if darker >= 0.04:
                best = min(best, (abs(darker - 0.1) + 1.5 * hue, t))
        shades[s] = best[1]
    return shades


def _gap(cells: np.ndarray, sole: int) -> int | None:
    """The column between the two feet, the empty one that leaves the most of the lowest rows on both sides, or None."""
    for rows in (4, 3, 2, 1):
        filled = opaque(cells[sole - rows + 1:sole + 1]).sum(axis=0)
        empty = [x for x in np.nonzero(filled == 0)[0] if min(filled[:x].sum(), filled[x:].sum()) >= 2 * rows]
        if empty:
            best = max(min(filled[:x].sum(), filled[x:].sum()) for x in empty)
            columns = [x for x in empty if min(filled[:x].sum(), filled[x:].sum()) == best]
            return int(columns[len(columns) // 2])
    return None


def _seam(cells: np.ndarray, luma: dict, top: int, sole: int, gap: int) -> dict[int, int]:
    """Column per row, from the gap between the feet up to the top: along see-through cells between the legs and the
    darkest line. Leaving the figure costs more than any colour, or the way round pale cloth would be the cheapest."""
    width = cells.shape[1]
    cost = np.vectorize(lambda s: 4.0 if s == TRANSPARENT else 0.15 + 3 * luma[s], otypes=[float])(cells)
    for y in range(top, sole + 1):
        xs = np.nonzero(cells[y] != TRANSPARENT)[0]
        inside = np.arange(xs.min(), xs.max() + 1) if len(xs) else xs
        cost[y, inside[cells[y, inside] == TRANSPARENT]] = 0
        # A row on one side of the feet's gap is one thigh, the other one covered: the line stays beside it.
        if len(xs) and (xs.max() < gap or xs.min() > gap):
            cost[y] = 0
            cost[y, inside] = 4
    # One sole may be lower than the other: start on the lowest row with both feet.
    both = opaque(cells[:, :gap]).any(axis=1) & opaque(cells[:, gap:]).any(axis=1)
    start = int(np.nonzero(both)[0].max())
    path = {y: gap for y in range(start, sole + 1)}
    total = {gap: 0.0}
    back = []
    for y in range(start - 1, top - 1, -1):
        step = {}
        for x, c in total.items():
            for nx in (x, x - 1, x + 1):
                if 0 <= nx < width:
                    v = c + cost[y, nx] + (0.05 if nx != x else 0)
                    if nx not in step or v < step[nx][0]:
                        step[nx] = (v, x)
        back.append((y, step))
        total = {x: v for x, (v, _) in step.items()}
    x = min(total, key=lambda k: (total[k], abs(k - gap)))
    for y, step in reversed(back):
        path[y] = x
        x = step[x][1]
    return path


def _hem(cells: np.ndarray, outline: str, top: int, sole: int, seam: dict[int, int]) -> np.ndarray | None:
    """Mask of a robe or skirt that hangs over both legs, or None: cloth drawn across the line between the legs and
    much wider than the legs below it (trousers are about as wide as the two legs they split into)."""
    across = [y for y, x in seam.items() if cells[y, x] != TRANSPARENT]
    if not across:
        return None
    last = max(across)
    widths = opaque(cells).sum(axis=1)
    below = widths[last + 1:min(last + 4, sole + 1)]
    if not len(below) or widths[top:last + 1].max() < 1.6 * below.mean():
        return None
    boots = set(cells[last + 1:sole + 1].ravel().tolist())
    cloth = opaque(cells) & ~np.isin(cells, sorted(boots | {outline}))
    cloth[last + 1:] = False
    edge = {}
    for x in range(cells.shape[1]):
        ys = np.nonzero(cloth[:, x])[0]
        if len(ys):
            y = int(ys.max())
            edge[x] = y + 1 if cells[y + 1, x] == outline else y
    xs = np.nonzero(opaque(cells[top:last + 1]).any(axis=0))[0]
    # A column with no colour of its own (a slit, or cloth in the boots' colour) goes by its neighbours.
    line = np.interp(xs, sorted(edge), [edge[x] for x in sorted(edge)]) if edge else np.full(len(xs), last)
    # A slit up to four columns to its edges keeps what is seen through it: the hem moves as one piece.
    line = [min(line[max(0, i - 4):i + 1].max(), line[i:i + 5].max()) for i in range(len(line))]
    mask = np.zeros(cells.shape, bool)
    for x, y in zip(xs, line):
        mask[top:int(y) + 1, x] = opaque(cells[top:int(y) + 1, x])
    return mask


def _without_strays(cells: np.ndarray) -> np.ndarray:
    """Drops loose pieces under a tenth of the largest one."""
    labels = _components(opaque(cells), diagonal=True)
    counts = np.bincount(labels.ravel())
    if len(counts) < 3:
        return cells
    kept = [k for k in range(1, len(counts)) if 10 * counts[k] >= counts[1:].max()]
    return np.where(np.isin(labels, kept), cells, TRANSPARENT)


def _leg(cells: np.ndarray, top: int) -> Leg:
    cells = _without_strays(cells)
    rows = np.nonzero(opaque(cells).any(axis=1))[0]
    top, sole = max(top, int(rows.min())), int(rows.max())
    span = {y: np.nonzero(cells[y] != TRANSPARENT)[0] for y in range(top, sole + 1)}
    width = {y: len(xs) for y, xs in span.items()}
    # The boot narrows from its widest row up to the ankle; a shaft of one width would go on, so it is capped.
    ankle = max(range(max(top, sole - 4), sole + 1), key=lambda y: (width[y], -y))
    while ankle - 1 > top and sole - ankle < max(4, (sole - top) // 3) and 0 < width[ankle - 1] <= width[ankle]:
        ankle -= 1
    middle = np.zeros(cells.shape[0])
    last = 0.0
    for y, xs in span.items():
        last = middle[y] = (xs.min() + xs.max()) / 2 if len(xs) else last
    centre = middle.copy()
    for y in range(top, ankle + 1):
        centre[y] = middle[max(top, y - 2):min(ankle, y + 2) + 1].mean()
    return Leg(cells, top, ankle, sole, centre)


def _edges(cells: np.ndarray, top: int) -> np.ndarray:
    """Cells beside a see-through one. The top row is left out: the leg goes on under the body there."""
    empty = np.pad(cells == TRANSPARENT, 1, constant_values=True)
    beside = empty[:-2, 1:-1] | empty[2:, 1:-1] | empty[1:-1, :-2] | empty[1:-1, 2:]
    beside[:top + 1] = False
    return beside & opaque(cells)


def _stretch(leg: Leg, n: int) -> list[int]:
    """The n rows to draw from hip to ankle. A shorter leg slides up under the body, so its top rows go; a longer
    one repeats the row of the thigh that differs least from the next."""
    rows = list(range(leg.top, leg.ankle + 1))
    if n <= len(rows):
        return rows[len(rows) - n:]
    thigh = rows[1:max(2, len(rows) // 2)] or rows[:1]
    plain = min(thigh, key=lambda y: (int((leg.cells[y] != leg.cells[min(y + 1, leg.ankle)]).sum()), y))
    at = rows.index(plain)
    return rows[:at] + [plain] * (n - len(rows)) + rows[at:]


def _draw(leg: Leg, outline: str, hip: tuple[int, float], middle: float, foot_y: int, pad: int,
          dx: int, lift: int, knee: int, tilt: int) -> np.ndarray:
    """The leg bent to one pose, on a canvas of the grid's size with `pad` more columns on both sides."""
    canvas = np.full((leg.cells.shape[0], leg.cells.shape[1] + 2 * pad), TRANSPARENT, dtype="<U1")
    was_edge = np.zeros(canvas.shape, bool)
    edges = _edges(leg.cells, leg.top)
    hip_y, hip_x = hip

    def paint(sy: int, x: int, y: int, shift: int) -> None:
        if 0 <= y < canvas.shape[0]:
            canvas[y, pad + x + shift] = leg.cells[sy, x]
            was_edge[y, pad + x + shift] = edges[sy, x]

    boot = np.nonzero(opaque(leg.cells[min(leg.ankle + 1, leg.sole):leg.sole + 1]).any(axis=0))[0]
    heel, toe = int(boot.min()), int(boot.max())

    def rise(x: float) -> int:
        far = (toe - x) if tilt > 0 else (x - heel)
        return _round(abs(tilt) * far / max(1, toe - heel))

    drop = foot_y - leg.sole - lift
    ankle_y = leg.ankle + drop - rise(leg.centre[leg.ankle])
    # Between the ankle and the boot's middle: one boot is often drawn from the front and the other from the side.
    boot_shift = _round(middle + dx - (leg.centre[leg.ankle] + (heel + toe) / 2) / 2)
    ankle_x = leg.centre[leg.ankle] + boot_shift
    n = max(2, ankle_y - hip_y + 1)
    rows = _stretch(leg, n)
    # One more row under a tilted boot, whose top edge slants away from the shin.
    for i, sy in enumerate(rows + ([leg.ankle] if tilt else [])):
        t = min(1.0, i / (n - 1))
        shift = _round(hip_x + (ankle_x - hip_x) * t + knee * (1 - abs(2 * t - 1)) - leg.centre[sy])
        for x in np.nonzero(leg.cells[sy] != TRANSPARENT)[0]:
            paint(sy, int(x), ankle_y - n + 1 + i, shift)
    for sy in range(leg.ankle + 1, leg.sole + 1):
        for x in np.nonzero(leg.cells[sy] != TRANSPARENT)[0]:
            paint(sy, int(x), sy + drop - rise(x), boot_shift)
    # Rows that moved apart bare the colour behind the outline, and small holes.
    holes = _components(~opaque(canvas), diagonal=False)
    small = np.isin(holes, [k for k, c in enumerate(np.bincount(holes.ravel())) if k and c <= 2])
    canvas[small] = outline
    canvas[_edges(canvas, hip_y) & ~was_edge] = outline
    return _without_strays(canvas)


def _frames(art: Art, near: Leg, far: Leg, hem: np.ndarray | None, outline: str,
            hip_offsets: list[tuple[int, int]], step: int, pad: int) -> list[np.ndarray]:
    """The eight drawings, on canvases with `pad` more columns on both sides."""
    height, width = near.cells.shape
    foot_y = art.joints["foot"][1]
    share = step / STEP
    dx = [_round(1.8 * step) - step * i for i in range(4)] + [_round(v * share) for v in SWING]
    middle = sum(float(leg.centre[leg.top:leg.top + 4].mean()) for leg in (near, far)) / 2
    apart = max(1, _round(HIP * share))
    shades = {**far_shades(art.palette), TRANSPARENT: TRANSPARENT}
    shaded = np.vectorize(shades.get, otypes=["<U1"])
    frames = []
    for i, (hx, hy) in enumerate(hip_offsets):
        canvas = np.full((height, width + 2 * pad), TRANSPARENT, dtype="<U1")
        top = min(near.top, far.top) if hem is None else int(np.nonzero(hem.any(axis=1))[0].min())
        for leg, k, side in ((far, (i + 4) % FRAMES, apart), (near, i, -apart)):
            drawn = _draw(leg, outline, (top + hy, middle + side + hx), middle, foot_y, pad,
                          dx[k], _round(LIFT[k] * share), _round(KNEE[k] * share), _round(TILT[k] * share))
            drawn = shaded(drawn) if leg is far else drawn
            canvas = np.where(opaque(drawn), drawn, canvas)
        if hem is not None:
            ys, xs = np.nonzero(hem)
            cloth = np.full(canvas.shape, TRANSPARENT, dtype="<U1")
            sink = min(hy, foot_y - int(ys.max()))      # a hem on the ground stays on it
            for y, x in zip(ys, xs):
                cloth[y + sink, pad + x + hx + SWAY[i]] = art.layers["legs"][y, x]
            columns = np.nonzero(opaque(cloth).any(axis=0))[0]
            low = {x: int(np.nonzero(opaque(cloth[:, x]))[0].max()) for x in columns}
            for x in range(canvas.shape[1]):
                canvas[:low[min(max(x, columns.min()), columns.max())] + 1, x] = TRANSPARENT
            canvas = np.where(opaque(cloth), cloth, canvas)
        frames.append(canvas)
    return frames


def _held(ctx: Context, art: Art, rig: dict, frames: list[dict], own: dict) -> dict[str, dict]:
    """Offsets the unit needs on the template: what it holds must not sink below the foot row with the body, and a
    weapon carried beside a shield is in the back hand, so it follows that arm. Frames where the unit already moves
    the layer are left alone."""
    foot_y = art.joints["foot"][1]
    found: dict[str, dict] = {}
    for i, frame in enumerate(frames):
        totals = total_offsets(rig, frame.get("offsets", {}), art.unit_id)
        for layer in rig["equipment"]:
            if layer not in art.layers or layer in own.get(str(i), {}).get("offsets", {}):
                continue
            old = list(frame.get("offsets", {}).get(layer, (0, 0)))
            x, y = old
            if layer == "weapon" and "shield" in art.layers:
                x += totals["back_arm"][0] - totals["front_arm"][0]
                y += totals["back_arm"][1] - totals["front_arm"][1]
            low = int(np.nonzero(opaque(art.layers[layer]).any(axis=1))[0].max())
            y -= max(0, low + totals[layer][1] + y - old[1] - max(foot_y, low))
            if [x, y] != old:
                found.setdefault(str(i), {})[layer] = [x, y]
    return found


def draft_walk(ctx: Context, unit: Unit, force: bool) -> list[str]:
    """Writes legs_walk0.txt to legs_walk7.txt, lists them in parts.json, and gives unit.json the action and the
    offsets of what the unit holds. Returns the lines to print."""
    what = f"unit '{unit.id}'"
    if unit.data.get("palette_swap"):
        raise SpriteError(f"{what} is a palette swap and moves like its base; draft the walk on the base unit")
    rig_name, rig = rig_for(ctx, unit)
    template = unit.data.get("actions", {}).get("walk", TEMPLATE)
    if "walk" not in ctx.project["action_order"] or "walk" not in ctx.project["frames"]:
        raise SpriteError(f"{what}: the config has no walk action; merge it from the default config first (docs/config.md)")
    own = unit.data.get("overrides", {}).get("walk", {})
    action = resolve_action(ctx, "walk", template, rig_name, own, [], what)
    keys = [f"legs@{f.get('swap', {}).get('legs')}" for f in action.frames]
    if (keys != [f"legs@walk{i}" for i in range(FRAMES)]
            or not {"legs", "torso", "front_arm", "back_arm"} <= set(rig["parts"])):
        raise SpriteError(f"{what}: the drafts are drawn for the humanoid rig and {TEMPLATE}'s legs@walk0 to "
                          f"legs@walk{FRAMES - 1}, but this walk uses {', '.join(keys)}")
    files = {key: f"legs_walk{i}.txt" for i, key in enumerate(keys)}
    art = load_art(ctx, unit, skip_swaps=keys)
    spec = read_json(unit.source / "parts.json")
    existing = ([f for f in files.values() if (unit.source / f).exists()]
                + [k for k in keys if spec.get("swaps", {}).get(k, files[k]) != files[k]])
    if existing and not force:
        raise SpriteError(f"{what}: refusing to overwrite {existing} (pass --force to replace them)")

    cells = art.layers["legs"]
    luma = {s: float(_oklab(rgb)[0]) ** 3 for s, rgb in art.palette.items()}
    rows = np.nonzero(opaque(cells).any(axis=1))[0]
    top, sole = int(rows.min()), int(rows.max())
    edge = cells[_edges(cells, top)]
    symbols, counts = np.unique(edge, return_counts=True)
    outline = str(symbols[np.argmax(counts)])
    gap = _gap(cells, sole)
    if gap is None:
        raise SpriteError(f"{what}: the feet in the legs layer are not drawn apart, so its two legs cannot be told "
                          "apart; draw the legs@walk files by hand")
    seam = _seam(cells, luma, top, sole, gap)
    hem = _hem(cells, outline, top, sole, seam)
    legs = cells
    if hem is not None:
        legs = np.where(hem, TRANSPARENT, cells)
        seam = _seam(legs, luma, int(np.nonzero(opaque(legs).any(axis=1))[0].min()), sole, gap)
    split = np.array([seam.get(y, gap) for y in range(cells.shape[0])])[:, None]
    columns = np.arange(cells.shape[1])[None, :]
    # The line between two joined legs belongs to both: each needs its outline once they part.
    left, right = (_leg(np.where(side, legs, TRANSPARENT), top) for side in (columns <= split, columns >= split))
    # Seen a little from above, the leg nearer the viewer stands lower; level feet: the one to the back.
    near, far = (right, left) if right.sole > left.sole else (left, right)

    totals = [total_offsets(rig, f.get("offsets", {}), what) for f in action.frames]
    hips = [(t["torso"][0] - t["legs"][0], t["torso"][1] - t["legs"][1]) for t in totals]
    want = max(1, _round((STEP if hem is None else ROBE_STEP) * drawn_height(ctx, unit) / 80))
    width = cells.shape[1]
    pad = width + 4 * want
    for step in range(want, 0, -1):
        frames = _frames(art, near, far, hem, outline, hips, step, pad)
        if not any(opaque(f[:, :pad]).any() or opaque(f[:, pad + width:]).any() for f in frames):
            break
    else:
        if hem is not None:
            # The hem sways sideways whatever the step, so a robe that touches the grid's edge leaves it at every step.
            xs = np.nonzero(hem.any(axis=0))[0]
            shifts = [hx + s for (hx, _), s in zip(hips, SWAY)]
            if xs.min() + min(shifts) < 0 or xs.max() + max(shifts) >= width:
                raise SpriteError(f"{what}: the robe or skirt in the legs layer reaches the edge of the {width}-column "
                                  "grid, and its sway in the walk takes it outside at any step; draw the legs@walk "
                                  "files by hand")
        raise SpriteError(f"{what}: the grid is {width} columns wide, too narrow for these legs even at the shortest "
                          "step; draw the legs@walk files by hand")

    for f, name in zip(frames, files.values()):
        write_new(unit.source / name, grid_bytes(f[:, pad:pad + width]), force)
    spec.setdefault("swaps", {}).update(files)
    write_new(unit.source / "parts.json", json_bytes(spec), True)
    lines = [f"wrote legs_walk0.txt to legs_walk{FRAMES - 1}.txt and listed them in parts.json",
             f"nearer leg: the {'left' if near is left else 'right'} one; the planted foot goes back {step} art px a frame"]
    if hem is not None:
        lines.append(f"the robe or skirt over the legs ({int(hem.sum())} cells) moves as one piece")

    data = read_json(unit.source / "unit.json")
    if "walk" not in data.setdefault("actions", {}):
        data["actions"]["walk"] = template
        lines.append(f'unit.json: added the action "walk": "{template}"')
    held = _held(ctx, art, rig, action.frames, own.get("frames", {}))
    if held:
        patches = data.setdefault("overrides", {}).setdefault("walk", {}).setdefault("frames", {})
        for i, offsets in held.items():
            patches.setdefault(i, {}).setdefault("offsets", {}).update(offsets)
        layers = sorted({layer for offsets in held.values() for layer in offsets})
        lines.append(f"unit.json: added walk overrides for {', '.join(layers)} on frames {', '.join(held)}")
    if data != unit.data:
        write_new(unit.source / "unit.json", json_bytes(data), True)
    return lines
