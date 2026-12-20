"""Private entry point for the Codex plugin. Keep the CLI's default runner unchanged."""

from __future__ import annotations

import json
import os
import queue
import re
import sys
import threading
import time
from pathlib import Path
from collections.abc import Iterator

from .codexrun import _result_png, codex_home, hold_lock
from .common import SpriteError, sha256_file

GENERATION_KIND = "image_gen.generation"
# Codex writes the generation to the session record around the time the tool returns; wait this long for it.
RECORD_WAIT_SECONDS = 5.0
# C0/C1 controls and bidi overrides from unit.json or a --note must not reach the agent's terminal raw.
_UNSAFE = re.compile("[\x00-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def _request_line(payload: dict) -> str:
    # ensure_ascii=False keeps prompts readable (the agent passes them on verbatim); escape only the unsafe characters.
    text = json.dumps(payload, ensure_ascii=False)
    return _UNSAFE.sub(lambda m: f"\\u{ord(m.group()):04x}", text)


def _rollout(thread: str) -> Path:
    matches = sorted((codex_home() / "sessions").glob(f"*/*/*/rollout-*{thread}.jsonl"))
    if not matches:
        raise SpriteError(f"cannot find the session record of Codex thread {thread} under {codex_home() / 'sessions'}")
    return matches[-1]


def _cli_version(rollout: Path, thread: str) -> str | None:
    """The Codex version from this thread's session_meta, among the first records of its session file."""
    with rollout.open(encoding="utf-8", errors="replace") as f:
        for _, line in zip(range(20), f):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            payload = rec.get("payload") or {}
            if rec.get("type") == "session_meta" and payload.get("id") == thread:
                return payload.get("cli_version")
    return None


def _generations(rollout: Path, offset: int) -> tuple[list[dict], int]:
    """Image generations recorded after `offset`, and the offset after the last complete line read."""
    with rollout.open("rb") as f:
        f.seek(offset)
        data = f.read()
    end = data.rfind(b"\n") + 1  # a line still being written is read next time
    found = []
    for line in data[:end].splitlines():
        try:
            rec = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        payload = rec.get("payload") or {}
        item = payload.get("item") if rec.get("type") == "event_msg" else None
        if (payload.get("type") == "item_completed" and isinstance(item, dict)
                and item.get("type") == "Extension" and item.get("kind") == GENERATION_KIND):
            found.append(item)
    return found, offset + end


def _reply_lines() -> queue.Queue:
    """stdin lines on a queue, so a reply can be waited for with a timeout; None marks the end of input."""
    lines: queue.Queue = queue.Queue()

    def read():
        try:
            for line in sys.stdin:
                lines.put(line)
        except OSError:  # the terminal went away
            pass
        lines.put(None)

    threading.Thread(target=read, daemon=True).start()
    return lines


def _check_references(item: dict, references: list[Path]) -> str | None:
    used = item.get("inputImages") or []
    paths = [str(Path(i.get("path", "")).resolve()) for i in used if isinstance(i, dict)]
    wanted = [str(p.resolve()) for p in references]
    if paths != wanted:
        return f"the call attached {paths or 'no reference images'} instead of {wanted or 'none'}"
    for image, path in zip(used, references):
        if image.get("sha256") and image["sha256"] != sha256_file(path):
            return f"reference {path.name} changed during the call"
    return None


def native_runs(prompts: list[str], references: list[Path], timeout: float) -> tuple[str | None, Iterator[dict]]:
    """(Codex version, runs). The checks run now; each run's request is printed only when the caller asks for it.

    The reply only acknowledges the tool call. The picture is the call's own record in this
    thread's session file, never a file the model saved."""
    thread = os.environ.get("CODEX_THREAD_ID", "")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", thread):
        raise SpriteError("native image generation requires a Codex session with CODEX_THREAD_ID")
    if not sys.stdin.isatty():
        # Refused before any request is shown: an agent never sees a prompt it cannot acknowledge.
        raise SpriteError("start the plugin command with an interactive terminal (tty=true)")
    rollout = _rollout(thread)
    # Held for the whole command, so two generating commands in one thread cannot take each other's images.
    lock = hold_lock(f"codex-{thread}", "another dotomata command is generating in this Codex thread; "
                                        "wait for it to finish")
    return _cli_version(rollout, thread), _runs(prompts, references, timeout, rollout, lock)


def _runs(prompts: list[str], references: list[Path], timeout: float, rollout: Path, lock) -> Iterator[dict]:
    try:
        replies = _reply_lines()
        for i, prompt in enumerate(prompts, 1):
            offset = rollout.stat().st_size
            print(_request_line({"run": i, "batch": len(prompts), "prompt": prompt,
                                 "references": [str(p.resolve()) for p in references]}), flush=True)
            try:
                reply = replies.get(timeout=timeout)
            except queue.Empty:
                reply = ""
                timed_out = True
            else:
                timed_out = False
            ended = reply is None
            reply = (reply or "").strip()
            found, offset = _generations(rollout, offset)
            deadline = time.monotonic() + RECORD_WAIT_SECONDS
            while reply == "done" and not found and time.monotonic() < deadline:
                time.sleep(0.25)
                more, offset = _generations(rollout, offset)
                found += more
            image, error = None, None
            if len(found) > 1:
                error = f"found {len(found)} image generations in this thread for one prompt; refusing an ambiguous result"
            elif timed_out:
                error = f"no reply within {timeout:g} s; generation.timeout_seconds"
            elif reply != "done":
                error = reply[:300] or "Codex image generation interrupted"
            elif not found:
                error = "no image generation in this Codex thread's session record for the call"
            else:
                item = found[0]
                image, broken = _result_png(item)
                if image is None:
                    error = ("the session record's result is not a PNG" if broken
                             else f"image generation {item.get('status') or 'failed'}: {item.get('failure') or 'no result'}")
                elif not isinstance(item.get("revisedPrompt"), str):
                    image, error = None, "the session record gives no revisedPrompt for the generation"
                elif item["revisedPrompt"].split() != prompt.split():
                    # Links the picture to this request: a stray generation in the same window is not taken.
                    # Only the words count, so a call that rewraps the lines still matches.
                    image, error = None, "the generation's prompt is not this run's prompt"
                else:
                    error = _check_references(item, references)
                    if error:
                        image = None
            yield {"image": image, "error": error, "calls": max(1, len(found))}
            if ended or timed_out or len(found) > 1:
                return
    finally:
        lock.close()


if __name__ == "__main__":
    from .cli import main

    sys.exit(main(native_images=native_runs))
