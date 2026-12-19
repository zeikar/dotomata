---
name: sprite
description: Create, revise or resume a dotomata animated pixel art sprite sheet for a game character or creature, from a description, a reference or adopted card art. Includes hand fixes, rigged motions, GIF review and build verification.
---

# Make an animated sprite

Read [Running dotomata in Codex](../../workflow.md) for the command and built-in image generation protocol. Follow [Sprites](../../../docs/sprites.md), especially “Segments and checkpoints” and the relevant rig and template sections. Work in this conversation.

## Start or resume

Identify the unit path under the configured source directory. For a new unit, agree on its design, kind, colours, equipment and attack, then write `unit.json` as documented. Include its signature feature and what sets it apart. For a card-only unit keep its design and add the sprite keys. Include blink for visible eyes if supported.

Run `DOTOMATA checkpoint <unit>`. Use `approved` to resume at the first unfinished segment. If a review is pending, show the existing results before spending more generations. If complete, confirm what to redo. A palette swap goes straight to the final segment and only needs checkpoint 3.

## Candidates

- For a design pass default to `DOTOMATA generate <unit> --batch 3` within the configured limits. Use `--from-art` for adopted card art. Otherwise start without a reference. A user-prepared block reference goes in the unit folder as a distinct `ref_<name>.png` and straight to the size pass with `--design-from-file`.
- At checkpoint 1a, inspect the designs against the description and any card art. Choose the closest design yourself, including candidates that failed only on size. If it already passes and fits, present it at checkpoint 1. Otherwise record `checkpoint <unit> --record 1 --reject --candidate candidate_N.png --note "Design pick, size pass next. Agent check: <why>"`. On resume look for that prefix in `checkpoints.json` since the last approval of 1. Reuse that pick unless the user requested a new design.
- Run `reduce` on the pick. Reuse a reduced reference only if its record matches that candidate. Follow the docs' size pass with `--design-from-file` and the three cleanup variants using the actual grid height and block size. If repeated size passes fail, show the documented reduced-reference fallback and its loss of detail. Only the user may choose it.
- **Stop at checkpoint 1.** Show the design choice, reference, sheets and usable candidates, height versus target, width warnings and counts. Exclude size failures from adoption. For REVIEW, ask the user to judge body height without the held item. Check originality and consistency with any card art. Record only their answer with `checkpoint --record 1`, the candidate (or approved reduced reference) and their reason.

## Hand fixes and animation

1. Require `checkpoint <unit> --require 1`. Convert the approved source. Keep an existing conversion of the same source for hand-fix revisions. After a changed adoption, reconvert with `--force` and start fresh edits. Inspect the numbered `convert_zoom.png` against the source grid, write `fixes.json`, then run `fix`. Check the face, outline, equipment and fringe on `fixed_zoom.png`. Record checkpoint 2 yourself with a note starting `Agent check:` explaining the review.
2. Require `checkpoint <unit> --require 2`. Initialize parts for a new grid, preserving the mask on motion-only revisions. Assign layers and joints, check the foot point, draw hidden cells, swaps and the down pose. Use unit overrides for motion corrections. Run `parts` and `assemble`, inspect every frame and resolve warnings before `build`. For a palette swap skip both requirements and use `palette-swap` instead.
3. Run `DOTOMATA verify <unit>`. **Stop at checkpoint 3.** Show the output GIF and zoom, fixed preview, fixed cell counts and share, newly drawn cells, generation count and checks. Compare with any card art or the base GIF for a swap. Record only the user's decision and reason. For cell revisions reject checkpoint 2 and return to hand fixes. Use `fix --from-png` for edits to the transparent `fixed_edit.png`. Verify the finished unit again after revisions.
