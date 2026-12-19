---
name: card-art
description: Make or revise dotomata character card illustrations with a bust crop, recolour a variant, or create 16:9 battle and menu backgrounds. Use for unit paths or background IDs such as backgrounds/forest_path.
---

# Make card art or a background

Read [Running dotomata in Codex](../../workflow.md) for the command and built-in image generation protocol. Follow the matching section of [Card art and backgrounds](../../../docs/card-art.md). Identify the unit path or background ID with the user. Work in this conversation.

## Prepare candidates

- **Unit** — Agree on missing `unit.json` fields. Include a distinctive silhouette, colours and signature item in an English design shared with the sprite. Run `DOTOMATA art status <unit>`. For a recolour, use the base adoption and bust, agree on `recolor.json` if needed and go straight to `art build`. For an existing sprite ensure `art dot-ref` is current. Use `DOTOMATA art generate <unit> --batch 3`. The tool supplies the configured style and sprite references.
- **Background** — For `backgrounds/<id>`, agree on the layout, colours and scene in `background.json`. Pass just the ID to `DOTOMATA bg status <id>` and `DOTOMATA bg generate <id> --batch 3`.

Three is the default here. Respect a different count the user requested, configured limits and any requested variants. On resume, review outstanding candidates before generating more.

## Review and build

Show the comparison sheet. Check character identity, originality, signature feature, absence of text and room for a square face crop. For a battle scene check the ground and contrast behind the sprites. Exclude invalid candidates. **Wait for the user's pick** before running `art adopt` or `bg adopt`. Use their reason for `--note`.

For a card, propose and show a square crop inside the picture respecting `art.bust_min_side`, then record it with `art bust <unit> --rect X Y W H`. Run `art build <unit>` or `bg build <id>` and show the outputs. For a recolour, compare against the base. Finish with `DOTOMATA verify` without a unit so a card-only unit needs no sprite.
