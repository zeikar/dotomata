"""Step 5: build frames from motion templates (integer offsets and swaps, no rotation).

Offsets chain through the rig: a part moves with its parent part and an
equipment layer moves with the part that carries its joint, so a template that
lowers the torso also lowers the head, arms, helmet and shield.
"""

from __future__ import annotations

import copy
from collections import deque
from dataclasses import dataclass, replace

import numpy as np

from .common import TRANSPARENT, Context, SpriteError, Unit, load_unit, opaque
from .parts import Art

FRAME_KEYS = {"offsets", "swap", "replace"}


@dataclass
class Action:
    name: str
    template: str
    frames: list[dict]
    frame_ms: int
    strike_frame: int      # -1 when the action has no strike
    airborne: set[int]
    overlay_part: str | None = None
    # loop, hold (stay on the last frame) or once (then back to idle); None when the config has no table
    playback: str | None = None


def motion_source(ctx: Context, unit: Unit) -> Unit:
    """A palette swap moves exactly like its base unit."""
    swap = unit.data.get("palette_swap")
    return load_unit(ctx, swap["base"]) if swap else unit


def resolve_actions(ctx: Context, unit: Unit, rig_name: str) -> list[Action]:
    src = motion_source(ctx, unit)
    what = f"unit '{unit.id}'"
    chosen = src.data.get("actions", {})
    overrides = src.data.get("overrides", {})
    airborne = src.data.get("airborne", {})
    # A config older than an action (blink) has no row for it: without this it was silently left out.
    unknown = sorted(set(chosen) - set(ctx.project["action_order"]))
    if unknown:
        raise SpriteError(f"{what}: actions {unknown} are not in the config's action_order; add them to action_order "
                          "and frames, with their templates (the default config `dotomata init` writes has them)")
    actions = []
    for name in ctx.project["action_order"]:
        if name in chosen:
            actions.append(resolve_action(ctx, name, chosen[name], rig_name, overrides.get(name, {}),
                                          airborne.get(name, []), what))
    for name in ctx.project["required_actions"].get(rig_name, []):
        if name not in chosen:
            raise SpriteError(f"{what}: rig '{rig_name}' requires action '{name}'")
    return actions


def resolve_action(ctx: Context, name: str, tname: str, rig_name: str, ov: dict, airborne: list,
                   what: str) -> Action:
    """One action from its template plus the unit's override, with every frame-count and strike rule checked."""
    template = ctx.project["templates"].get(tname)
    if template is None:
        raise SpriteError(f"{what}: action '{name}' uses unknown template '{tname}'")
    if template.get("action") != name:
        raise SpriteError(f"{what}: template '{tname}' is for action '{template.get('action')}', not '{name}'")
    if template["rig"] != rig_name:
        raise SpriteError(f"{what}: template '{tname}' is for rig '{template['rig']}', unit uses '{rig_name}'")
    counts = ctx.project["frames"]
    frames = copy.deepcopy(template["frames"])
    frame_ms = ov.get("frame_ms", template.get("frame_ms", ctx.project["frame_ms"]))
    strike = ov.get("strike_frame", template.get("strike_frame", -1))
    for index, patch in ov.get("frames", {}).items():
        i = int(index)
        if not 0 <= i < len(frames):
            raise SpriteError(f"{what}: override for {name} frame {i} is out of range")
        _merge_frame(frames[i], patch, f"{what} override {name} frame {i}")
    if len(frames) != counts[name]:
        raise SpriteError(f"{what}: action '{name}' has {len(frames)} frames, expected {counts[name]}")
    for i, frame in enumerate(frames):
        extra = set(frame) - FRAME_KEYS
        if extra:
            raise SpriteError(f"{what}: {name} frame {i} has unknown keys {sorted(extra)}")
    if name in ctx.project["strike_actions"]:
        if not 0 <= strike <= ctx.project["max_windup_frames"]:
            raise SpriteError(f"{what}: action '{name}' strike frame {strike} must be 0..{ctx.project['max_windup_frames']}"
                              " (the target reacts on the strike frame, so wind-up stays short)")
    elif strike != -1:
        raise SpriteError(f"{what}: action '{name}' must not have a strike frame")
    air = set(airborne)
    if any(not 0 <= i < len(frames) for i in air):
        raise SpriteError(f"{what}: airborne frames {sorted(air)} for '{name}' are out of range")
    part = template.get("overlay_part")
    if part is not None and (not isinstance(part, str) or part not in ctx.project["rigs"][rig_name]["parts"]
                             or len(frames) != 1 or "replace" in frames[0] or part not in frames[0].get("swap", {})):
        raise SpriteError(f"{what}: {name} overlay_part must name a rig part swapped in a single frame")
    return Action(name, tname, frames, int(frame_ms), int(strike), air, part, playback_of(ctx, name, what))


PLAYBACK_MODES = ("loop", "hold", "once")
# The actions that keep going: an expression's overlay is placed on their frames, and they loop where a config has no
# playback table.
LOOPING = ("idle", "walk", "run", "sit")


def playback_of(ctx: Context, name: str, what: str) -> str | None:
    """How a player plays the action, from the config's `playback` (an action not listed plays once).
    A config older than the key gives None: its motion JSON stays as committed, and players go by the names."""
    table = ctx.project.get("playback")
    if table is None:
        return None
    if not isinstance(table, dict):
        raise SpriteError(f"{what}: the config's playback must be an object of action: mode")
    mode = table.get(name, "once")
    if mode not in PLAYBACK_MODES:
        raise SpriteError(f"{what}: playback for '{name}' is {mode!r}; use one of {list(PLAYBACK_MODES)}")
    return mode


def _merge_frame(frame: dict, patch: dict, what: str) -> None:
    for key, value in patch.items():
        if key == "offsets" or key == "swap":
            frame.setdefault(key, {}).update(value)
        elif key == "replace":
            if value is None:
                frame.pop("replace", None)
            else:
                frame["replace"] = value
        else:
            raise SpriteError(f"{what}: unknown key '{key}'")


def total_offsets(rig: dict, offsets: dict, what: str) -> dict[str, tuple[int, int]]:
    known = {"root"} | set(rig["parts"]) | set(rig["equipment"])
    for key, value in offsets.items():
        if key not in known:
            raise SpriteError(f"{what}: offset for unknown layer '{key}'")
        if not (isinstance(value, list) and len(value) == 2 and all(isinstance(v, int) for v in value)):
            raise SpriteError(f"{what}: offset for '{key}' must be two integers (got {value})")
    totals: dict[str, tuple[int, int]] = {"root": tuple(offsets.get("root", (0, 0)))}

    def resolve(layer: str) -> tuple[int, int]:
        if layer in totals:
            return totals[layer]
        if layer in rig["parts"]:
            parent = rig["parts"][layer]
        else:
            parent = rig["joints"][rig["equipment"][layer]]
        px, py = resolve(parent)
        ox, oy = offsets.get(layer, (0, 0))
        totals[layer] = (px + ox, py + oy)
        return totals[layer]

    for layer in list(rig["parts"]) + list(rig["equipment"]):
        resolve(layer)
    return totals


def compose_frame(art: Art, rig: dict, frame: dict, cell: tuple[int, int], anchor: tuple[int, int],
                  exclude=(), what: str = "") -> tuple[np.ndarray, int | None]:
    """Returns (cell-sized symbol grid, bottom row of the foot part or None for replace frames)."""
    cw, ch = cell
    canvas = np.full((ch, cw), TRANSPARENT, dtype="<U1")
    totals = total_offsets(rig, frame.get("offsets", {}), what)
    if "replace" in frame:
        name = frame["replace"]
        if name not in art.variants:
            raise SpriteError(f"{what}: unit has no variant '{name}' in parts.json")
        drawing, (fx, fy) = art.variants[name]
        rx, ry = totals["root"]
        _paint(canvas, drawing, anchor[0] - fx + rx, anchor[1] - fy + ry, what)
        return canvas, None

    swaps = frame.get("swap", {})
    for layer in swaps:
        if f"{layer}@{swaps[layer]}" not in art.swaps:
            raise SpriteError(f"{what}: unit has no swap '{layer}@{swaps[layer]}' in parts.json")
    fx, fy = art.joints["foot"]
    foot_bottom = None
    for layer in rig["draw_order"]:
        if layer in exclude:
            continue
        drawing = art.swaps[f"{layer}@{swaps[layer]}"] if layer in swaps else art.layers.get(layer)
        if drawing is None:
            continue
        dx, dy = totals[layer]
        ox, oy = anchor[0] - fx + dx, anchor[1] - fy + dy
        _paint(canvas, drawing, ox, oy, f"{what} layer '{layer}'")
        if layer == rig["foot_part"]:
            rows = np.nonzero(opaque(drawing).any(axis=1))[0]
            foot_bottom = int(rows.max()) + oy
    return canvas, foot_bottom


def _paint(canvas: np.ndarray, drawing: np.ndarray, ox: int, oy: int, what: str) -> None:
    ys, xs = np.nonzero(opaque(drawing))
    if not len(ys):
        return
    cy, cx = ys + oy, xs + ox
    h, w = canvas.shape
    if cy.min() < 0 or cx.min() < 0 or cy.max() >= h or cx.max() >= w:
        raise SpriteError(f"{what}: drawing leaves the {w}x{h} cell (spans x {cx.min()}..{cx.max()}, y {cy.min()}..{cy.max()})")
    canvas[cy, cx] = drawing[ys, xs]


@dataclass
class Assembled:
    action: Action
    frames: list[np.ndarray]
    foot_bottoms: list[int | None]


def stand_anchor(kind: dict, rig: dict, what: str) -> tuple[int, int]:
    """Where the foot joint goes in every frame but the down pose: the kind's foot
    point, or for a rig with an air_height (the flyer) the air point that many rows
    above the cell bottom, so it hovers. Its down pose still lands on the foot point."""
    if "air_height" not in rig:
        return tuple(kind["foot"])
    air = rig["air_height"]
    foot_x, foot_y = kind["foot"]
    if not isinstance(air, int) or not 0 < kind["cell"][1] - air < foot_y:
        raise SpriteError(f"{what}: air_height {air} must put the air point inside the cell, above the foot point "
                          f"(cell height {kind['cell'][1]}, foot y {foot_y})")
    return foot_x, kind["cell"][1] - air


def action_anchor(ctx: Context, action_name: str, kind: dict, rig: dict, what: str) -> tuple[int, int]:
    return tuple(kind["foot"]) if action_name in ctx.project["feet_exempt_actions"] else stand_anchor(kind, rig, what)


def assemble_unit(ctx: Context, unit: Unit, art: Art) -> list[Assembled]:
    rig = ctx.project["rigs"][art.rig_name]
    kind = ctx.project["kinds"][unit.kind]
    cell = tuple(kind["cell"])
    result = []
    for action in resolve_actions(ctx, unit, art.rig_name):
        anchor = action_anchor(ctx, action.name, kind, rig, f"unit '{unit.id}'")
        frames, bottoms = [], []
        for i, frame in enumerate(action.frames):
            canvas, bottom = compose_frame(art, rig, frame, cell, anchor, what=f"unit '{unit.id}' {action.name} frame {i}")
            frames.append(canvas)
            bottoms.append(bottom)
        result.append(Assembled(action, frames, bottoms))
    return result


def measure_height(ctx: Context, unit: Unit, art: Art, assembled: list[Assembled]) -> int:
    """Opaque height of idle frame 0 without the rig's height_excludes layers
    (weapon, staff, bow). A flyer (a rig with air_height) is measured without that
    frame's wing swaps, on the mid-wing base pose the size pass fits to the kind height."""
    rig = ctx.project["rigs"][art.rig_name]
    kind = ctx.project["kinds"][unit.kind]
    idle = next((a for a in assembled if a.action.name == "idle"), None)
    if idle is None:
        raise SpriteError(f"unit '{unit.id}' has no idle action to measure")
    frame = idle.action.frames[0]
    if "air_height" in rig:
        frame = {k: v for k, v in frame.items() if k != "swap"}
    canvas, _ = compose_frame(art, rig, frame, tuple(kind["cell"]),
                              stand_anchor(kind, rig, f"unit '{unit.id}'"),
                              exclude=set(rig["height_excludes"]), what=f"unit '{unit.id}' idle frame 0")
    rows = np.nonzero(opaque(canvas).any(axis=1))[0]
    return int(rows.max() - rows.min() + 1)


# ---------------------------------------------------------------- warnings

def _components(mask: np.ndarray, diagonal: bool) -> np.ndarray:
    """Labels the connected True regions of mask (0 = not in mask), 4- or 8-connected."""
    labels = np.zeros(mask.shape, np.int32)
    h, w = mask.shape
    steps = [(-1, 0), (1, 0), (0, -1), (0, 1)] + ([(-1, -1), (-1, 1), (1, -1), (1, 1)] if diagonal else [])
    n = 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if labels[y0, x0]:
            continue
        n += 1
        labels[y0, x0] = n
        queue = deque([(y0, x0)])
        while queue:
            y, x = queue.popleft()
            for dy, dx in steps:
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not labels[ny, nx]:
                    labels[ny, nx] = n
                    queue.append((ny, nx))
    return labels


def enclosed(canvas: np.ndarray) -> tuple[int, int]:
    """(regions, cells) of transparency the figure closes in: not 4-connected to the cell's border."""
    labels = _components(~opaque(canvas), diagonal=False)
    outside = set(np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))) - {0}
    inside = (labels > 0) & ~np.isin(labels, list(outside))
    return len(np.unique(labels[inside])), int(inside.sum())


def pieces(canvas: np.ndarray) -> int:
    """Separate pieces of the drawing (8-connected)."""
    return int(_components(opaque(canvas), diagonal=True).max())


def motion_warnings(ctx: Context, unit: Unit, art: Art, assembled: list[Assembled]) -> list[str]:
    """What the build checks do not catch, compared with the rest pose (idle frame 0): standing
    frames with cells below the foot row (a planted staff, a fist), frames with more see-through
    cells closed in (more regions or more cells) or more separate pieces than at rest (a part cut
    loose by an offset), and `added` cells that change the rest pose (for a flyer, its swap-free
    base pose, as the height check measures it). Frames that replace the figure (the down pose)
    are skipped."""
    rig = ctx.project["rigs"][art.rig_name]
    kind = ctx.project["kinds"][unit.kind]
    foot_y = kind["foot"][1]
    idle = next((a for a in assembled if a.action.name == "idle"), None)
    if idle is None:
        return []
    rest = idle.frames[0]
    rest_holes, rest_pieces = enclosed(rest), pieces(rest)
    below, holes, loose = [], [], []
    for a in assembled:
        for i, (frame, spec) in enumerate(zip(a.frames, a.action.frames)):
            if "replace" in spec:
                continue
            name = f"{a.action.name}_{i}"
            standing = a.action.name not in ctx.project["feet_exempt_actions"] and i not in a.action.airborne
            if standing and opaque(frame[foot_y + 1:]).any():
                below.append(f"{name} ({int(opaque(frame[foot_y + 1:]).sum())})")
            regions, cells = enclosed(frame)
            if regions > rest_holes[0] or cells > rest_holes[1]:
                holes.append(f"{name} ({regions} in {cells} cells)")
            if (n := pieces(frame)) > rest_pieces:
                loose.append(f"{name} ({n})")
    notes = []
    if below:
        at_rest = " (at rest too: the drawing itself reaches below the feet)" if any(b.startswith("idle_0 ") for b in below) else ""
        notes.append(f"cells below the foot row (y {foot_y}) in standing frames: {', '.join(below)}{at_rest}")
    if holes:
        notes.append(f"more see-through holes closed in by the figure than at rest ({rest_holes[0]} in {rest_holes[1]} cells): "
                     + ", ".join(holes))
    if loose:
        notes.append(f"more separate pieces than at rest ({rest_pieces}): {', '.join(loose)}")
    anchor = stand_anchor(kind, rig, f"unit '{unit.id}'")
    blink = next((a for a in assembled if a.action.name == "blink"), None)
    if blink is not None:
        # The engine shows the blink in place of idle frame 0: anything but the @blink swap makes the figure jump.
        expected = copy.deepcopy(idle.action.frames[0])
        expected.setdefault("swap", {}).update({k: v for k, v in blink.action.frames[0].get("swap", {}).items() if v == "blink"})
        rest_closed, _ = compose_frame(art, rig, expected, tuple(kind["cell"]), anchor, what=f"unit '{unit.id}' blink")
        if (rest_closed != blink.frames[0]).any():
            notes.append("the blink frame differs from idle frame 0 beyond its @blink swap: give overrides.blink.frames.0 "
                         "the same offsets and swaps as idle frame 0")
    frame0 = idle.action.frames[0]
    if "air_height" in rig:
        frame0 = {k: v for k, v in frame0.items() if k != "swap"}
    what = f"unit '{unit.id}' idle frame 0"
    pose, _ = compose_frame(art, rig, frame0, tuple(kind["cell"]), anchor, what=what)
    fx, fy = art.joints["foot"]
    for layer, mask in art.added.items():
        without, _ = compose_frame(replace(art, layers={**art.layers, layer: np.where(mask, TRANSPARENT, art.layers[layer])}),
                                   rig, frame0, tuple(kind["cell"]), anchor, what=what)
        changed = np.argwhere(pose != without)
        if len(changed):
            dx, dy = total_offsets(rig, frame0.get("offsets", {}), what)[layer]
            y, x = changed[0] - np.array([anchor[1] - fy + dy, anchor[0] - fx + dx])
            notes.append(f"{len(changed)} added '{layer}' cells change the rest pose, first at ({x},{y})")
    return notes


def frame_room(assembled: list[Assembled]) -> list[str]:
    """Per action, the fewest free columns left and right and free rows above the figure, inside the
    cell's 1-px empty border, with the frame that has them: how much a motion may still move."""
    lines = []
    for a in assembled:
        least = {}
        for i, frame in enumerate(a.frames):
            cols = np.nonzero(opaque(frame).any(axis=0))[0]
            rows = np.nonzero(opaque(frame).any(axis=1))[0]
            if not len(cols):
                continue
            room = {"left": int(cols.min()) - 1, "right": frame.shape[1] - 2 - int(cols.max()), "above": int(rows.min()) - 1}
            for side, n in room.items():
                if side not in least or n < least[side][0]:
                    least[side] = (n, i)
        if least:
            lines.append(f"{a.action.name}: " + ", ".join(f"{side} {n} (frame {i})" for side, (n, i) in least.items()))
    return lines
