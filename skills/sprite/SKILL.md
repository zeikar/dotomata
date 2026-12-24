---
name: sprite
description: Create, revise or resume a dotomata animated pixel art sprite sheet for a game character or creature. Use for a new design, a reference image, adopted card art, a palette swap or a unit waiting at a sprite checkpoint.
argument-hint: "<unit>"
---

# Make an animated pixel sprite

Read the execution instructions for your host, [Codex](../references/codex.md) or [Claude Code](../references/claude.md). They define `DOTOMATA` and how to generate images. Follow [Sprites](../../docs/sprites.md), including the [project setup and rules](../../docs/sprites.md#project-setup-and-rules). Resolve links relative to this skill.

## Start or resume

- Identify the unit path under the configured source folder. For a new unit agree on its kind, rig, attack, equipment, colours, signature feature and any references. Start at segment 1, which writes `unit.json`. Preserve the design when adding sprite keys to a card-only unit.
- For an existing unit run `DOTOMATA checkpoint <unit>`. Follow `approved` to the first unfinished segment. A new approval of 1 voids the old approvals of 2 and 3. If `changed_since_approval` is there, the outputs are not the ones the user approved. Tell them, show the current GIF and ask for checkpoint 3 again. If complete, ask what to redo unless the user already specified the revision. Review pending results before generating more.
- Include [walking or running](../../docs/sprites.md#walking-and-running), or [sitting or cheering](../../docs/sprites.md#sitting-and-cheering), only when requested for a humanoid. Pass the requested actions to the artist. Adding them to a finished unit is a segment 3 revision.
- A palette swap only needs segment 3 and checkpoint 3. Skip both prior requirements and show its GIF beside the base unit's GIF.

## Running one segment

Use the [sprite artist's segment instructions](../../agents/sprite-artist.md) for both delegated and local work. The main conversation owns all decisions, user interaction and `checkpoint --record`.

- In Codex, run segment 1 yourself. Automatically spawn a separate subagent for each of segments 2 and 3 when delegation is available and allowed. Otherwise run them locally. Check the prerequisite before dispatch.
- In Claude Code, dispatch `dotomata:sprite-artist` once per segment or pass.
- For local work follow only the relevant segment and its preconditions, then resume this skill.

For a delegated segment, send the exact `DOTOMATA` invocation, absolute project root and paths to `docs/sprites.md` and `agents/sprite-artist.md`, unit path, segment number and the user's feedback verbatim. For segment 1 include the agreed unit data, pass, batch size, variants, reference and any `--height`. Flag a changed adoption or a requested rebuild of existing outputs explicitly. Wait for the worker, check its files and report, and resolve blockers before proceeding. Never let workers overlap on the unit.

## Segment 1 — candidates

1. If `checkpoints.json` exists, read it in order. The latest rejection of 1 starting with `Design pick, size pass next` since the last approval of 1 marks the current design. Resume its size pass even after later size rejections, unless the user requests another design. A user-prepared block reference goes straight to the size pass with `--design-from-file`, skipping 1a.
2. Otherwise run one design pass. Use `--from-art` for adopted card art. Without card art start without a scale reference unless explicitly requested.
3. **Checkpoint 1a is yours.** Inspect the design sheet and any card art. Pick the closest match in face, outfit, colours, equipment and signature feature, including designs that failed on height. If the pick already passes and fits, go to checkpoint 1. Otherwise record the pick and proceed directly to the size pass.

   ```sh
   DOTOMATA checkpoint <unit> --record 1 --reject --candidate candidate_N.png --note "Design pick, size pass next. Agent check: <why>"
   ```

4. Run one size pass on the pick. For a raised weapon, use the whole figure's height for `--height` so the head-to-foot height hits the target. Follow the documented cleanup variants. If size passes repeatedly fail, offer the untouched `reduce` reference with its record as a fallback. Show the blur in small details and explain the extra hand fixes. Only the user may choose it.
5. **Stop at checkpoint 1.** Show the design sheet, your pick and why, the size reference and sheet when used, then the usable candidates. Give height versus target, width warnings, calls this time, total and cap. Exclude `FAIL` from adoption. For `REVIEW`, explain the held item and ask the user to judge head to foot. Ask about originality and whether the result matches the card art, if any. If the user prefers another design, redo the size pass with their pick.

## Segment 2 — hand fixes

Require `DOTOMATA checkpoint <unit> --require 1` before any work. Run segment 2 on the adopted source. **Checkpoint 2 is yours.** Inspect `fixed_zoom.png` for face, outline, equipment, fringe and stray cells. Check the edit counts by category and share. Repeat segment 2 if needed. Record approval with a note starting `Agent check:` explaining what you reviewed, then continue.

## Segment 3 — animation

Require `DOTOMATA checkpoint <unit> --require 2` except for a palette swap. Run segment 3 and confirm `DOTOMATA verify <unit>` passes.

**Stop at checkpoint 3.** Show the output GIF and zoom, checks, newly drawn cells and generation count. Include the fixed preview and edit counts when applicable. Compare with the adopted card art again. For hand-fix issues, reject checkpoint 2 and resume segment 2. For user edits, import the transparent `fixed_edit.png` with `fix --from-png`. Keep the mask on motion-only revisions.

## Recording decisions

Use the [checkpoint commands](../../docs/sprites.md#recording-checkpoints). At 1 and 3 record only the user's explicit answer and their reason. At 1 name the candidate or use `--approve --reference` for the chosen reduced fallback. Record rejections with `--reject` and carry the feedback into the redo. Verify again after revisions.
