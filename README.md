# dotomata

**English** | [简体中文](https://github.com/zeikar/dotomata/blob/main/README.zh-CN.md)

**AI pixel art sprite generator for 2D games.** Turn a character description or concept art into an animated sprite sheet. dotomata (*dot + automata*) checks every frame and exports a transparent PNG and a motion JSON with frame positions and timing. Every sprite is rebuilt from committed sources and verified pixel for pixel, so AI-generated characters can be version-controlled and checked like code.

[Codex plugin](#install-as-a-codex-plugin) · [Claude Code plugin](#install-as-a-claude-code-plugin) · [Python CLI](#use-the-standalone-cli) · [Unity and web](#play-a-sprite-in-unity-or-on-the-web) · **[Live demo](https://zeikar.dev/dotomata/)**

![Animated pixel art sprites made with dotomata: Penny with a shield and Lumi with a bow idle, blink, walk, run and attack beside Dewdrop, a small slime](https://raw.githubusercontent.com/zeikar/dotomata/main/docs/images/demo.gif)

![AI concept art to pixel art sprite: card art on the left of each pair, the pixel sprite drawn from it on the right](https://raw.githubusercontent.com/zeikar/dotomata/main/docs/images/art-to-sprite.png)

## What makes it different

- **Every build is checked.** A sheet is written only if the figure is the target height, its feet sit on the foot row in every standing frame, it stays within the palette cap, it has no semi-transparent pixels, nothing touches the cell border, and every required action has its exact frame count.
- **Reproducible rebuilds.** Every output is rebuilt from committed sources (the generated image, the grid, the hand-fix list, the part data). Outputs carry no dates, paths or tool versions, and the dependencies are pinned, so the same sources give the same pixels. `dotomata verify` rebuilds everything and compares it with what is on disk.
- **Provenance for every generated image.** Each run records its prompt, references, Codex version, generation count and the image's sha256. The image is read from its own Codex session record, never from a file the model saved, and a duplicate of any recorded image is refused.
- **Human checkpoints.** You pick the base pose and approve the final animation. Both plugins record each decision and its reason. The CLI enforces the order of approvals and a generation cap per character.
- **Rigged motions, not generated frames.** The image model draws one standing pose. Parts (head, torso, arms, legs, weapon, shield...) are split on a shared rig, and motion templates move them by whole pixels, so every frame stays on the same grid and palette, and a new character reuses every animation.

## How it works

1. **Concept art** (optional): a card illustration of the character, which the sprite is then drawn from.
2. **Base pose**: Codex draws one standing pose on magenta. A size pass shrinks the chosen design to the target height in code and has the model clean it up on that grid.
3. **Pixel grid and palette**: the background is keyed out, the model's pixel grid is found and colours are reduced to a small palette.
4. **Hand fixes**: cell-level edits in a list (from an agent, or painted by you), counted per category.
5. **Parts and rig**: each cell is assigned to a part; joints, hidden cells and alternative drawings are added.
6. **Motions**: templates assemble idle, attack, hit and down, with optional guard and blink. Humanoids can also [walk and run](https://github.com/zeikar/dotomata/blob/main/docs/sprites.md#walking-and-running), and [sit and cheer](https://github.com/zeikar/dotomata/blob/main/docs/sprites.md#sitting-and-cheering); `parts --draft-walk` drafts the walk's leg drawings. Sprites are side view, facing right.
7. **Output**: sheet, mask, motion JSON and previews, after every check passes.

## Requirements

- [uv](https://docs.astral.sh/uv/). It installs the pinned Python 3.12, Pillow and numpy on first run.
- For new artwork, access to Codex image generation. The Codex plugin uses the built-in image tool. Claude Code and the standalone CLI run `codex exec` through a signed-in [Codex CLI](https://github.com/openai/codex). Conversion, builds and verification work offline once dependencies are installed.

## Install as a Codex plugin

The plugin generates images directly in your local Codex conversation. It needs interactive terminal support and read access to the session's record under `$CODEX_HOME/sessions`, where it takes each picture from. No separate API key is required. The first command installs dotomata's pinned Python dependencies through uv, which Codex may ask you to approve.

Run these commands in a terminal with a recent Codex CLI.

```sh
codex plugin marketplace add zeikar/dotomata
codex plugin add dotomata@dotomata
```

For a local checkout, use `codex plugin marketplace add /path/to/dotomata` in the first step. Codex installs a cached copy, so reinstall the plugin after editing the checkout.

Start a new Codex session in your game project. In the CLI, type `$` to [select a skill](https://learn.chatgpt.com/docs/build-skills) or try one of these prompts.

```text
$dotomata:sprite Make an animated sprite sheet for a lantern-carrying slime.
$dotomata:sprite Make a mail carrier with a shield, a walk cycle and a run cycle.
$dotomata:card-art Make a portrait and bust for knight.
$dotomata:card-art Draw a battle scene for backgrounds/forest_path.
```

Both skills offer to initialize a new project. Codex generates one candidate at a time and shows a comparison sheet for your pick. For sprites, it also asks you to review the final GIF.

When subagents are available, Codex automatically delegates pixel fixes to one subagent and animation to another. It reviews the fixes before starting animation. Image generation and approvals stay in your conversation. Without subagents, Codex completes the same steps directly.

## Install as a Claude Code plugin

```
/plugin marketplace add zeikar/dotomata
/plugin install dotomata@dotomata
```

To use a local clone instead (for example while changing dotomata), add it as a directory marketplace and install the plugin into your project, then run `/reload-plugins` in Claude Code:

```sh
claude plugin marketplace add /path/to/dotomata
claude plugin install dotomata@dotomata --scope project
```

Declaring the marketplace only in the project's `.claude/settings.json` may not be picked up by `/reload-plugins` in a session that is already running; use the two commands above.

The plugin adds two skills and an agent:

- `/dotomata:sprite <unit>`: makes an animated sprite through three segments, stopping for you to adopt a candidate and to approve the final GIF.
- `/dotomata:card-art <unit>` or `/dotomata:card-art backgrounds/<id>`: card art (2:3 portrait and bust) or a 16:9 background, from one batch you pick from.
- `sprite-artist`: the agent the sprite skill dispatches for each segment.

The skills check the prerequisites on first use and offer to create `dotomata.json` in your project.

## Use the standalone CLI

```sh
uvx dotomata --help            # run without installing
uv tool install dotomata       # or install it (pipx: pipx install --python 3.12 dotomata)
```

dotomata pins its Python, Pillow and numpy versions exactly so rebuilds stay identical, so install it as a tool in its own environment rather than into a project's environment. Or clone the repository and run it from your project root:

```sh
git clone https://github.com/zeikar/dotomata
uv run --project /path/to/dotomata dotomata --help
```

Every path in the config is relative to the directory you run it from (or `--root`).

## Quick start

With either plugin, you can start by describing a character. To set up the same example by hand, run this in your game project folder.

```sh
uvx dotomata init        # writes dotomata.json and sprites/.gitignore
```

Every command works the same way: `uvx dotomata generate knight`, `uvx dotomata build knight`, `uvx dotomata verify`. After `uv tool install dotomata`, drop the `uvx`: `dotomata init`. The examples below write `dotomata` for either.

Describe a character in `sprites/source/knight/unit.json`:

```json
{
  "id": "knight",
  "kind": "humanoid",
  "name": "Knight",
  "colors": ["#3f5a8c", "#c9cdd4", "#8c2f2f"],
  "equipment": ["shield", "weapon"],
  "design": "A stocky young knight with short copper hair, a dented steel breastplate over a navy tunic and a red scarf. He carries a round wooden shield with a white star, his signature item, and a short sword.",
  "actions": {"idle": "humanoid_idle", "attack": "shield_bash", "hit": "humanoid_hit", "guard": "guard_raise", "down": "humanoid_down"}
}
```

Then run `$dotomata:sprite knight` in Codex or `/dotomata:sprite knight` in Claude Code. With the standalone CLI, follow [Your first unit](https://github.com/zeikar/dotomata/blob/main/docs/sprites.md#your-first-unit): `generate`, `reduce`, `checkpoint`, `convert`, `fix`, `parts`, `assemble`, `build`, `verify`.

## Outputs

`dotomata build knight` writes to `build/sprites/knight/` (configurable):

| File | Content |
|---|---|
| `knight_sheet.png` | Transparent sprite sheet: one row per action, one cell per frame. |
| `knight_mask.png` | White silhouette of the same layout, for hit flashes and tints. |
| `knight_motion.json` | Cell size, foot point, frame positions, timing, strike frames and any expression overlays. |
| `knight_preview.gif`, `knight_zoom.png` | Previews. |
| `knight_report.json` | Height, colours, hand-fixed and newly drawn cells, generations used, check results. |

Card art builds a full portrait and a square bust PNG. A background builds one PNG at the configured size.

## Play a sprite in Unity or on the web

Keep `<id>_sheet.png` and `<id>_motion.json` together. Both players use the same frame coordinates, timing and foot point. You can also [edit and rebuild all three samples](https://github.com/zeikar/dotomata/tree/main/examples) from their [source files](https://github.com/zeikar/dotomata/tree/main/examples/sprites/source) without generating new artwork.

| Sample files | Character | Actions | Web demo |
|---|---|---:|---|
| [Dewdrop](https://github.com/zeikar/dotomata/tree/main/examples/dewdrop) | Slime | 5 | [Play Dewdrop](https://zeikar.dev/dotomata/#dewdrop) |
| [Penny](https://github.com/zeikar/dotomata/tree/main/examples/penny) | Postal knight | 8 | [Play Penny](https://zeikar.dev/dotomata/#penny) |
| [Lumi](https://github.com/zeikar/dotomata/tree/main/examples/lumi) | Forest archer | 7 | [Play Lumi](https://zeikar.dev/dotomata/#lumi) |

**[Unity 6](https://github.com/zeikar/dotomata/tree/main/unity)** — Install the package from this Git URL in Package Manager.

```text
https://github.com/zeikar/dotomata.git?path=/unity
```

Copy the pair into `Assets/Dotomata/<id>/`. Select the sheet, choose **Assets → dotomata → Create Player** and press Play. The package slices the sheet and plays it on a `SpriteRenderer`.

**[Web demo](https://zeikar.dev/dotomata/)** — Compare **Walk** and **Run** on Penny or Lumi. Both blink without breaking stride. Choose **Attack** to see Penny bash with her shield or Lumi draw her bow. Click a frame to pause on that pose. Drop your own pair onto the page or use **Open files**. Both files stay in your browser.

**Godot 4** — There is no add-on yet. In an `AnimatedSprite2D`'s SpriteFrames panel, make one animation per action and add its frames from the sheet, using the motion JSON's `cell` as the frame size and skipping the empty cells at the end of a row. Set the speed to `1000 / frame_ms` FPS, turn looping off unless `playback` is `loop`, and set the node's texture filter to Nearest.

The web and Unity players reuse a crop of the blink pose. The build records [where the eyes go in each frame](https://github.com/zeikar/dotomata/blob/main/docs/sprites.md#expression-overlays). Only the player chooses when to blink, so rebuilding the same source gives the same output.

See the [web example](https://github.com/zeikar/dotomata/tree/main/examples/web) to run it locally or embed the [JavaScript module](https://github.com/zeikar/dotomata/blob/main/examples/web/dotomata.js) in your own page without a framework.

## Docs

- [Sprites](https://github.com/zeikar/dotomata/blob/main/docs/sprites.md): the workflow, file formats, rigs and templates, commands, checks, guardrails and reproduction.
- [Card art and backgrounds](https://github.com/zeikar/dotomata/blob/main/docs/card-art.md)
- [Configuration](https://github.com/zeikar/dotomata/blob/main/docs/config.md): every key of `dotomata.json`.

## Feedback

[Show your characters](https://github.com/zeikar/dotomata/discussions/3), [suggest what to add next](https://github.com/zeikar/dotomata/discussions/4) or [report a bug](https://github.com/zeikar/dotomata/issues). Any language is fine.

## License

The code, docs and sample sprites for Dewdrop, Penny and Lumi (including `docs/images/demo.gif`) are [MIT](https://github.com/zeikar/dotomata/blob/main/LICENSE). The other images in `docs/images/` show characters from the author's own game in development and are not covered by the MIT license.
