# Edit and rebuild the sample sprites

The [web player](web/) and [Unity package](../unity/) use the sheet PNG and motion JSON in [dewdrop/](dewdrop/), [penny/](penny/) and [lumi/](lumi/). Each folder also contains a mask, a preview GIF, an enlarged sheet and a build report.

Run these commands from the repository root with [uv](../README.md#requirements). The project includes all input images, so you can rebuild it without an image generator.

```sh
uv run --frozen dotomata --root examples verify --convert dewdrop penny lumi
```

This checks all six outputs per character and repeats the image conversion to check each grid and palette. It leaves the files in place.

## Try an edit

In [Lumi's unit.json](sprites/source/lumi/unit.json), find `run` inside `overrides`. Add `"frame_ms": 90,` just before `"frames"` to slow her run from 70 to 90 ms per frame. Preview the change in `examples/sprites/out/lumi/lumi_preview.gif` with the following command.

```sh
uv run --frozen dotomata --root examples assemble lumi
```

When you're ready, replace Lumi's six outputs and check the result.

```sh
uv run --frozen dotomata --root examples build lumi --force
uv run --frozen dotomata --root examples verify --convert lumi
```

[dotomata.json](dotomata.json) sets `paths.output` to `.` so the players can load the rebuilt files directly. It also sets the slime height to 15 pixels for Dewdrop.

## Inside the sources

- [Dewdrop](sprites/source/dewdrop/) starts from a small fixture image. Compare `grid.txt` with `body_blink.txt` to see how a blink changes the eyes.
- [Penny](sprites/source/penny/) starts from candidate 5. Her `fixes.json` moves the arm behind the envelope shield. The original generation records lack the Codex version. Her recorded final approval covers the shield motion and predates the walk and run cycles.
- [Lumi](sprites/source/lumi/) uses the shape of candidate 4 and the lighter skin of candidate 7. [skin_edit.json](sprites/source/lumi/skin_edit.json) lists the 90 cells changed before converting `approved_lumi.png`. Her [part drawings](sprites/source/lumi/parts.json) show how the hair, cloak and bow follow her stride.

The Korean review notes are summarized in English. The original prompts, image hashes and checkpoint decisions are preserved. See [the source file formats](../docs/sprites.md#folders-and-files) for the role of each file.
