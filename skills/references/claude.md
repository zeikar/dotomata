# Claude Code execution

Resolve the absolute plugin root two directories above the installed skill folder (`<root>/skills/<name>/SKILL.md`). Run from the user's game project. Substitute the absolute path for `${CLAUDE_PLUGIN_ROOT}` before running the command or passing it to an agent. In the shared instructions `DOTOMATA` means this invocation.

```sh
uv run --project "${CLAUDE_PLUGIN_ROOT}" dotomata <command> ...
```

Before generating, check `codex --version`, `codex login status` and `codex features list` for `image_generation`. If unavailable, explain the missing step (`npm install -g @openai/codex`, `codex login` or `codex features enable image_generation`). Other operations can still run.

- For a sprite design pass without card art, keep the default of one candidate unless the user requests a batch.
- Run card art and backgrounds in the main conversation.
- Each `generate` command runs its own Codex CLI batch. Run it in the foreground with the longest available timeout (600000 ms). Pass this instruction to the sprite agent for segment 1.
- Use Read to show images. Give the user a link to open the GIF.
