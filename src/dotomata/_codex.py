"""Private entry point for the Codex plugin. Keep the CLI's default runner unchanged."""

from __future__ import annotations

import io
import json
import os
import re
import sys
from pathlib import Path

from PIL import Image

from .codexrun import codex_home
from .common import SpriteError


def _images(folder: Path) -> set[Path]:
    if folder.is_symlink():
        raise SpriteError(f"refusing a symlink for the Codex thread folder: {folder}")
    try:
        return {p for p in folder.iterdir() if p.suffix.lower() == ".png" and not p.is_symlink() and p.is_file()}
    except FileNotFoundError:
        return set()  # Codex creates the directory on the first generation.
    except OSError as e:
        raise SpriteError(f"cannot list the Codex thread's generated images: {e}") from e


def native_runs(prompts: list[str], references: list[Path]) -> list[dict]:
    """One request at a time. The reply acknowledges the tool call, never supplies a file."""
    thread = os.environ.get("CODEX_THREAD_ID", "")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", thread):
        raise SpriteError("native image generation requires a Codex session with CODEX_THREAD_ID")
    folder = codex_home() / "generated_images" / thread
    runs = []
    for i, prompt in enumerate(prompts, 1):
        before = _images(folder)
        print(json.dumps({"run": i, "batch": len(prompts), "prompt": prompt,
                          "references": [str(p.resolve()) for p in references]}, ensure_ascii=False), flush=True)
        reply = sys.stdin.readline()
        try:
            fresh = _images(folder) - before
        except SpriteError as e:
            runs.append({"image": None, "error": str(e), "calls": 1})
            break
        if not reply and not fresh and not runs:
            raise SpriteError("start the plugin command with an interactive terminal (tty=true)")
        image, error = None, None
        if len(fresh) > 1:
            error = f"found {len(fresh)} new images in this thread for one prompt; refusing an ambiguous result"
        elif reply.strip() != "done":
            error = reply.strip()[:300] or "Codex image generation interrupted"
        elif not fresh:
            error = "no new PNG in this Codex thread's generated_images folder"
        else:
            try:
                path, = fresh
                data = path.read_bytes()
                with Image.open(io.BytesIO(data), formats=["PNG"]) as im:
                    im.load()
                image = data
            except (OSError, ValueError, Image.DecompressionBombError) as e:
                error = f"cannot read generated PNG: {e}"
        runs.append({"image": image, "error": error, "calls": max(1, len(fresh))})
        if not reply or len(fresh) > 1:
            break
    return runs


if __name__ == "__main__":
    from .cli import main

    sys.exit(main(native_images=native_runs))
