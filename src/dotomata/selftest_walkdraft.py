"""Selftest cases for `parts --draft-walk`, on two made-up figures: trousers with a planted staff, and a robe."""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np

from .assemble import assemble_unit, motion_warnings, pieces
from .build import render_outputs
from .common import CONFIG_NAME, Context, json_bytes, load_unit, opaque, read_grid, read_json, sha256_file
from .parts import load_art
from .selftest import expect, expect_error, run_cli
from .selftest_rigs import write_unit
from .walkdraft import _draw, _edges, _held, _leg, _seam, draft_walk, far_shades

# k outline, t/d trousers, b/c boots, r/q robe. The purple u is as dark as d: a shade picked by brightness takes it.
PALETTE = {"k": "#101010", "t": "#8a5030", "d": "#5f3520", "u": "#55285f", "b": "#b07040", "c": "#8c562f",
           "r": "#c02828", "q": "#8c1c1c", "s": "#f0c8a0"}
W, H = 44, 40
SOLE = H - 1
STAFF_X = 38


def box(cells: np.ndarray, x0: int, x1: int, y0: int, y1: int, fill: str) -> None:
    cells[y0:y1 + 1, x0:x1 + 1] = "k"
    cells[y0:y1, x0 + 1:x1] = fill


def figure(tmp: Path, uid: str, robe: int = 0, robe_left: int = 8, far_x: int = 21, far_sole: int = SOLE - 1, **extra) -> Path:
    """A 40 px figure facing right: head, torso, two arms, a staff on the foot row and two booted legs. The leg on
    the right stands one row higher, so it is the far one. `robe` is the bottom row of a robe over the legs, from column `robe_left`."""
    cells, mask = np.full((H, W), ".", dtype="<U1"), np.full((H, W), ".", dtype="<U1")

    def part(symbol: str, x0: int, x1: int, y0: int, y1: int, fill: str) -> None:
        box(cells, x0, x1, y0, y1, fill)
        mask[y0:y1 + 1, x0:x1 + 1] = symbol

    part("b", 12, 15, 12, 20, "s")
    part("h", 15, 25, 0, 10, "s")
    part("t", 15, 26, 11, 23, "u")
    part("T", STAFF_X, STAFF_X, 3, SOLE, "k")
    part("f", 27, STAFF_X - 1, 14, 16, "s")
    for x, sole in ((13, SOLE), (far_x, far_sole)):
        part("l", x, x + 5, 24, sole - 3, "t")                # the two thighs meet along a dark line
        part("l", x - 1, x + 5, sole - 4, sole, "b")
    if robe:
        part("l", robe_left, 33, 24, robe, "r")
        cells[26:32, 20] = "q"                                # a fold, to see that the robe stays whole
    else:
        cells[24:33, 13:27] = "k"
        cells[24:32, 14:19] = "t"
        cells[24:32, 20:26] = "t"
        mask[24:33, 13:27] = "l"
        cells[30, 30], mask[30, 30] = "t", "l"                # a stray cell
    unit = write_unit(tmp, uid, "humanoid", ["".join(r) for r in cells], ["".join(r) for r in mask],
                      {"neck": [20, 10], "shoulder": [26, 14], "hand": [36, 15], "hip": [20, 23], "foot": [20, SOLE]},
                      {"idle": "humanoid_idle", "attack": "staff_cast", "hit": "humanoid_hit", "down": "humanoid_down"},
                      ["kkkkk"], [2, 0], extra={"equipment": ["staff"], "height": 40, **extra})
    (unit / "palette.json").write_bytes(json_bytes({"colors": PALETTE}))
    return unit


def drafts(unit: Path) -> list[np.ndarray]:
    return [read_grid(unit / f"legs_walk{i}.txt", f"draft {i}") for i in range(8)]


def test_trousers(tmp: Path, real: dict) -> None:
    (tmp / CONFIG_NAME).write_bytes(json_bytes(real))
    ctx = Context(tmp, copy.deepcopy(real))
    own = {"walk": {"frames": {"1": {"offsets": {"staff": [0, -5]}}}}}
    folder = figure(tmp, "walker", overrides=own)
    before = read_json(folder / "unit.json")
    r = run_cli(tmp, "parts", "walker", "--draft-walk")
    expect(r.returncode == 0 and "unit.json: added" in r.stdout, f"draft failed: {r.stdout}{r.stderr}")
    drawn = drafts(folder)
    for i, d in enumerate(drawn):
        expect(d.shape == (H, W) and int(np.nonzero(opaque(d).any(axis=1))[0].max()) == SOLE, f"frame {i} is off the foot row")
        expect(pieces(d) == 1, f"frame {i} has loose cells")
        expect(not np.isin(d, ["u", "r", "q", "s"]).any(), f"frame {i} has a colour of another hue")
    # The near foot on the ground goes back by one step a frame, in its own colours; the far one is darker.
    soles = [int(np.nonzero(opaque(d[SOLE]))[0].min()) for d in drawn]
    expect(soles[1] - soles[2] == 3 and soles[5] - soles[6] == 3, f"the planted foot slides: {soles}")
    expect("b" in drawn[1][SOLE - 1] and "b" not in drawn[5][SOLE - 1] and "c" in drawn[5][SOLE - 1], "the far boot is not shaded")
    # Both legs keep an outline where they were joined.
    for i in (0, 3, 4, 7):
        for row in drawn[i][28:SOLE - 1]:
            xs = np.nonzero(row != ".")[0]
            ends = [x for x in xs if x - 1 not in xs or x + 1 not in xs]
            expect(all(row[x] == "k" for x in ends), f"frame {i} has a leg without its outline: {''.join(row)}")

    after = read_json(folder / "unit.json")
    walk = after["overrides"]["walk"]["frames"]
    expect(walk == {"1": {"offsets": {"staff": [0, -5]}}, "5": {"offsets": {"staff": [0, -2]}}}, f"staff overrides {walk}")
    expect(after["actions"].pop("walk") == "humanoid_walk" and after["actions"] == before["actions"], "actions changed")
    unit = load_unit(ctx, "walker")
    art = load_art(ctx, unit)
    assembled = assemble_unit(ctx, unit, art)
    _, checks = render_outputs(ctx, unit, art, assembled)
    expect(all(ok for _, ok, _ in checks), f"drafts fail the build checks: {checks}")
    low = [n for n in motion_warnings(ctx, unit, art, assembled) if n.startswith("cells below the foot row")]
    expect(low and "walk_" not in low[0], f"the staff sinks while walking: {low}")

    # Beside a shield the weapon is in the back hand, so it takes that arm's swing instead of the shield arm's.
    art.layers = {"legs": art.layers["legs"], "shield": art.layers["front_arm"], "weapon": art.layers["back_arm"]}
    rig = ctx.project["rigs"]["humanoid"]
    held = _held(ctx, art, rig, ctx.project["templates"]["humanoid_walk"]["frames"], {"4": {"offsets": {"weapon": [0, 0]}}})
    expect({i: o["weapon"][0] for i, o in held.items()} == {"0": 4, "1": 2, "3": -2, "5": -2, "7": 2}, f"weapon {held}")

    # A long stride moves rows two cells apart; what that bares turns into outline.
    near = _leg(np.where(np.arange(W) <= 19, art.layers["legs"], "."), 24)
    bent = _draw(near, "k", (24, 16.0), 16.0, SOLE, W, dx=20, lift=0, knee=0, tilt=3)
    expect(set(bent[_edges(bent, 24)]) == {"k"}, "a steep leg shows its inside at the edge")

    # Hand work is never lost without --force, and the same sources draft the same files.
    (folder / "legs_walk3.txt").write_text("edited", encoding="utf-8")
    r = run_cli(tmp, "parts", "walker", "--draft-walk")
    expect(r.returncode == 1 and "legs_walk3.txt" in r.stderr and "--force" in r.stderr, f"overwrote: {r.stdout}{r.stderr}")
    expect((folder / "legs_walk3.txt").read_text(encoding="utf-8") == "edited", "an edited draft was replaced")
    r = run_cli(tmp, "parts", "walker", "--draft-walk", "--force")
    expect(r.returncode == 0 and all((a == b).all() for a, b in zip(drawn, drafts(folder))), f"redraft differs {r.stderr}")


def test_robe(tmp: Path, real: dict) -> None:
    ctx = Context(tmp, copy.deepcopy(real))
    folder = figure(tmp, "robe", robe=33)
    lines = draft_walk(ctx, load_unit(ctx, "robe"), False)
    expect(any("moves as one piece" in line for line in lines), f"robe not found: {lines}")
    rest = load_art(ctx, load_unit(ctx, "robe")).layers["legs"][24:34, 8:34]
    for i, (d, dy) in enumerate(zip(drafts(folder), (0, 2, 0, -1, 0, 2, 0, -1))):
        found = [dx for dx in (-1, 0, 1) if (d[24 + dy:34 + dy, 8 + dx:34 + dx] == rest).all()]
        expect(len(found) == 1, f"frame {i}: the robe is not in one piece under the body")
        expect(not opaque(d[:24 + dy]).any() and opaque(d[SOLE]).any(), f"frame {i}: cells above the robe or no foot")
    # A robe down to the last row of the boots does not sink through the ground.
    folder = figure(tmp, "long", robe=SOLE - 1, far_sole=SOLE)
    draft_walk(ctx, load_unit(ctx, "long"), False)
    for i, d in enumerate(drafts(folder)):
        expect(set(d[SOLE - (i not in (1, 5)) - (i in (3, 7)), 14:28]) == {"k"}, f"frame {i}: the hem has left the ground")


def test_split_and_shades() -> None:
    # Pale trousers with no dark line between the legs are still split down the middle.
    pale = np.array([list(".sssssssss.")] * 12 + [list(".ssss.ssss.")] * 4)
    path = _seam(pale, {"s": 0.6}, 0, 15, 5)
    expect(sorted(path) == list(range(16)) and all(3 <= x <= 7 for x in path.values()), f"seam {path}")
    # One thigh covered: the visible one stays whole, though the line down its own back is the darkest.
    rows = [".kttttt........"] * 6 + [".ktttttkttttk.."] * 3 + [".ktttk..kttttk."] * 4
    for flip in (1, -1):
        legs = np.array([list(row[::flip]) for row in rows])
        path = _seam(legs, {"k": 0.0, "t": 0.3}, 0, 12, 7)
        sides = [(opaque(legs[y, :path[y]]).sum(), opaque(legs[y, path[y] + 1:]).sum()) for y in range(9)]
        expect(all(set(s) == {0, 6} for s in sides[:6]) and all(min(s) >= 4 for s in sides[6:]), f"split {sides}")
    shades = far_shades({s: tuple(bytes.fromhex(c[1:])) for s, c in PALETTE.items()})
    # The dark red has only the purple and the black below it: it keeps its colour.
    expect({s: shades[s] for s in "ktbrq"} == {"k": "k", "t": "d", "b": "c", "r": "q", "q": "q"}, f"shades {shades}")


def test_refusals(tmp: Path, real: dict) -> None:
    ctx = Context(tmp, copy.deepcopy(real))
    folder = figure(tmp, "together", far_x=19)
    files = {p.name: sha256_file(p) for p in folder.iterdir()}
    expect_error(lambda: draft_walk(ctx, load_unit(ctx, "together"), False), "not drawn apart")
    expect({p.name: sha256_file(p) for p in folder.iterdir()} == files, "a refused draft wrote something")
    unit = load_unit(ctx, "together")
    unit.data["rig"] = "beast"
    expect_error(lambda: draft_walk(ctx, unit, False), "is for rig 'humanoid'")
    unit.data["palette_swap"] = {"base": "x", "map": "palette_map.json"}
    expect_error(lambda: draft_walk(ctx, unit, False), "base unit")
    old = Context(tmp, copy.deepcopy(real))
    old.project["action_order"].remove("walk")
    expect_error(lambda: draft_walk(old, load_unit(old, "together"), False), "no walk action")
    figure(tmp, "edge", robe=33, robe_left=0)
    expect_error(lambda: draft_walk(ctx, load_unit(ctx, "edge"), False), "reaches the edge")


TESTS = [
    ("draft walk: foot row, even steps, outlines, shades of the same hue, staff, hand work kept",
     lambda real_ctx, tmp: test_trousers(tmp, real_ctx.project)),
    ("draft walk: the line between the legs, also with one thigh covered, and shades that keep the hue or the colour",
     lambda real_ctx, tmp: test_split_and_shades()),
    ("draft walk: a robe over the legs moves in one piece with the body", lambda real_ctx, tmp: test_robe(tmp, real_ctx.project)),
    ("draft walk: feet drawn together, a robe at the grid edge, another rig, a palette swap and an old config are refused",
     lambda real_ctx, tmp: test_refusals(tmp, real_ctx.project)),
]
