---
name: card-art
description: Make or revise dotomata character cards with a 2:3 portrait and square bust, recolour a variant, or create 16:9 battle and menu backgrounds. Use for a unit path or a background such as backgrounds/forest_path.
argument-hint: "<unit> | backgrounds/<id>"
---

# Make card art or a background

Read the execution instructions for your host, [Codex](../references/codex.md) or [Claude Code](../references/claude.md). They define `DOTOMATA` and how to generate images. Follow the [project setup and rules](../../docs/sprites.md#project-setup-and-rules) and the matching section of [Card art and backgrounds](../../docs/card-art.md). Resolve links relative to this skill.

Work in the main conversation. Identify the unit path or `backgrounds/<id>`. Review pending candidates before generating more. For `--batch N`, use the requested count or default to three. Pass any requested variants in order.

## Card art

1. If missing, write `unit.json` with the user. Include `id`, `kind`, English `name`, `colors` and an English `design` describing the silhouette, distinguishing features and one clear signature item. Leave `actions` for the sprite skill.
2. Run `DOTOMATA art status <unit>`. For `recolor`, skip generation, adoption and `dot_ref.png`. Require the base adoption and bust. If `recolor_rule` is false agree on the hue range and target and write `recolor.json`. Go straight to the build and compare against the base.
3. If `dot_reference` is true ensure `art dot-ref <unit>` is current. Resolve unclear design details with the user, then run `DOTOMATA art generate <unit> --batch N`. The command supplies the configured style and sprite references.
4. Show `<source>/<unit>/art/art_batch_*.jpg`. Inspect individual candidates in `<preview>/<unit>/art/`. Check originality, consistency with the sprite, the signature item, absence of text or framing and space for a square face crop.
5. After the user picks, run `art adopt <unit> --candidate art_candidate_N.png --note "<their reason>"`. Show a proposed face-centred square inside the picture, at least `art.bust_min_side` pixels wide. Record it with `art bust <unit> --rect X Y W H` and adjust if requested.
6. Run `art build <unit>` and show the full picture and bust in `<art_output>/<unit id>/`.

## Backgrounds

1. Write any missing `<source>/backgrounds/<id>/background.json` with the user. Include the ID, a configured layout, colours and an English scene description.
2. Pass just the ID to `DOTOMATA bg status <id>` and `DOTOMATA bg generate <id> --batch N`. Show `<source>/backgrounds/<id>/bg_batch_*.jpg`. For battle scenes check the flat ground band, quiet centre and large shapes at the sides.
3. After the user picks, run `bg adopt <id> --candidate bg_candidate_N.png --note "<their reason>"`, then `bg build <id>` and show the output.

## Review and verification

**Wait for the user's choice before either adoption.** Never adopt a candidate marked `invalid`. For a suspected mix-up compare hashes and use the documented `art invalidate` or `bg invalidate` when confirmed. Use `--force` to replace a placeholder or rebuild an output the user chose to replace. Finish with `DOTOMATA verify` without a unit, including for recolours. A named unit would require built sprite outputs.
