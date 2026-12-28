# dotomata: notes for coding agents

The [README's "What makes it different"](README.md#what-makes-it-different) is the product: AI-generated sprites that can be version-controlled, rebuilt and checked like code. The rules below keep it true. A change that weakens one needs the maintainer's explicit agreement first, even if a feature would be easier without it. The details live in the linked docs; change them there, not here.

## Core principles (do not break)

1. **One generated pose, rigged motion.** The image model never draws animation frames. Motion comes from rigs and templates ([docs](docs/sprites.md#rigs-and-motion-templates)), plus swaps and variants drawn on the unit's own grid.
2. **Every build is checked.** New actions, rigs and outputs go through the [build checks](docs/sprites.md#build-checks). No switch that skips them; a narrow, documented exemption (like `airborne`) is the most a feature gets.
3. **Reproducible from committed sources.** `dotomata verify` must reproduce every output byte for byte ([Reproduction](docs/sprites.md#reproduction)). A change that alters outputs on purpose rebuilds them in the same commit.
4. **Provenance and caps.** Generated images enter only through the generation commands and their [guardrails](docs/sprites.md#generation-guardrails). No path around the record, the duplicate check or the cap.
5. **Human checkpoints.** The person adopts the candidate and approves the final animation ([checkpoints](docs/sprites.md#segments-and-checkpoints)). Agents never approve those two in the person's place; they record only the person's explicit answer.

## Working in this repo

- Run `uv run dotomata selftest` before committing; CI runs it on every push and pull request.
- The docs are the specification. A change to commands, config keys, file formats or the motion JSON updates them, the README, and the [web player](examples/web/) and [Unity package](unity/) when they read the changed format.
- [README.zh-CN.md](README.zh-CN.md) is a short Chinese version of the README. Update it when a change touches what it covers: the features, requirements, install steps, first prompts, outputs, the motion JSON keys it names, engine support or license.
- Both plugins share `skills/` and `agents/`; host-specific steps live in `skills/references/claude.md` and `skills/references/codex.md`.
