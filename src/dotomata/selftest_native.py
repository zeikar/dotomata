"""Exercise the Codex plugin through its prompt/acknowledgement protocol, without generating images.

A fake session record stands in for the Codex thread: each "generation" is appended to it the
way Codex records an image_gen call, with the picture in `result`."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .common import read_json, sha256_file
from .selftest import expect, fake_codex_env, run_cli, write_project
from .selftest_art import art_fixture, art_tree


def _rollout(home: Path, thread: str) -> Path:
    path = home / "sessions/2026/12/20" / f"rollout-2026-12-20T00-00-00-{thread}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {"type": "session_meta", "payload": {"id": thread, "cli_version": "0.179.0"}}
    path.write_text(json.dumps(meta) + "\n")
    return path


def _record_generation(rollout: Path, prompt: str, image: bytes, references: list[Path] = ()) -> None:
    item = {"type": "Extension", "kind": "image_gen.generation", "id": f"exec-{hashlib.sha256(image).hexdigest()[:8]}",
            "status": "completed", "revisedPrompt": prompt, "result": base64.b64encode(image).decode(), "failure": None,
            "inputImages": [{"path": str(p), "sha256": sha256_file(p)} for p in references]}
    with rollout.open("a") as f:
        f.write(json.dumps({"type": "event_msg", "payload": {"type": "item_completed", "item": item}}) + "\n")


def _png(size=(1020, 1530)) -> bytes:
    with tempfile.TemporaryDirectory() as d:
        art_fixture(Path(d) / "a.png", size)
        return (Path(d) / "a.png").read_bytes()


def test_native(tmp: Path, real: dict) -> None:
    if os.name == "nt":
        return  # the plugin needs a terminal; the test drives it through a POSIX pseudo-terminal
    import pty
    import termios

    root, project = art_tree(tmp.resolve(), real)
    # A banned term in the exec-only wrapper must never reach the native prompt or its checks.
    project["generation"]["tool_instruction"] = "Do not mention Nintendo."
    write_project(root, project)
    env, log, sprite, _ = fake_codex_env(tmp)
    env["CODEX_THREAD_ID"] = "test-thread"
    home = Path(env["CODEX_HOME"])
    rollout = _rollout(home, env["CODEX_THREAD_ID"])
    other = _rollout(home, "other-thread")
    folder = home / "generated_images" / env["CODEX_THREAD_ID"]
    folder.mkdir(parents=True)
    source = root / project["paths"]["source"]
    out = root / project["paths"]["preview"]
    unit = source / "T003"
    art = unit / "art"
    style = root / project["art"]["style_reference"]
    cmd = [sys.executable, "-m", "dotomata._codex", "--root", str(root)]
    current = {"prompt": ""}

    def gen(record, image, references=(), prompt=None):
        _record_generation(record, current["prompt"] if prompt is None else prompt, image, references)

    def batch(args, replies, expected=0):
        """Runs a command on a pseudo-terminal, as the agent does, answering each request in turn."""
        requests = []
        master, slave = pty.openpty()
        attrs = termios.tcgetattr(slave)
        attrs[3] &= ~termios.ECHO
        termios.tcsetattr(slave, termios.TCSANOW, attrs)
        try:
            with subprocess.Popen(cmd + args, env={**os.environ, **env}, stdin=slave, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) as proc:
                os.close(slave)
                for reply in replies:
                    line = proc.stdout.readline()
                    expect(line.startswith("{"), f"expected a prompt, got {line!r}")
                    requests.append({**json.loads(line), "raw": line})
                    current["prompt"] = requests[-1]["prompt"]
                    answer = reply()
                    if answer is None:  # the agent's turn ends without a reply: the command is killed
                        proc.kill()
                        proc.communicate(timeout=30)
                        return requests, ""
                    if answer == "SILENT":  # no reply, past the timeout
                        time.sleep(2.5)
                        continue
                    os.write(master, (answer + "\n").encode())
                stdout, stderr = proc.communicate(timeout=30)
                expect(proc.returncode == expected, f"{args}: {stdout}{stderr}")
        finally:
            os.close(master)
        return requests, stdout + stderr

    card_png = _png()

    def fail():
        gen(other, _png((900, 1350)))  # another thread's picture is never taken
        return "tool refused"

    def draw_card():
        gen(rollout, card_png, [style])
        return "done"

    requests, text = batch(["art", "generate", "T003", "--batch", "2", "--variant", "a smile"], [fail, draw_card], 1)
    failed, card = read_json(art / "art_generation.json")["generations"]
    expect(failed["candidate"] is None and failed["error"] == "tool refused" and "total: 2 of 4" in text, text)
    expect(requests[0]["prompt"].endswith("For this candidate: a smile") and requests[1]["prompt"] == card["prompt"]
           and card["prompt"].startswith("Image: ") and requests[1]["references"] == [str(style)]
           and card["generator"] == "codex:image_gen" and card["codex_version"] == "0.179.0" and card["model"] is None
           and card["batch"] == failed["batch"] == "1-2", str(requests))
    expect(card["candidate"] == "art_candidate_2.png" and (art / "art_batch_1-2.jpg").is_file()
           and card["output_sha256"] == hashlib.sha256(card_png).hexdigest()
           == sha256_file(out / "T003/art" / card["candidate"]), str(card))
    result = run_cli(root, "art", "adopt", "T003", "--candidate", card["candidate"], "--note", "test")
    expect(result.returncode == 0, result.stderr)
    adopted = art / card["candidate"]

    def draw_sprite():
        gen(rollout, sprite.read_bytes(), [adopted])
        return "done"

    requests, text = batch(["generate", "T003", "--from-art"], [draw_sprite])
    entry = read_json(unit / "generation.json")["generations"][0]
    expect(requests[0]["references"] == [str(adopted)] and entry["reference"]["sha256"] == card["output_sha256"]
           and entry["measured_height"] == 15 and (out / "T003/batch_1-1.png").is_file(), text)

    # Provenance: a PNG the model saves itself, a call without the requested reference.
    def saved_file():
        (folder / "made_by_hand.png").write_bytes(_png((800, 1200)))
        return "done"

    def no_reference():
        gen(rollout, _png((700, 1050)))
        return "done"

    def other_prompt():
        gen(rollout, _png((650, 975)), [adopted], prompt="a preview the agent drew for the user")
        return "done"

    _, text = batch(["generate", "T003", "--from-art", "--batch", "3"], [saved_file, no_reference, other_prompt], 1)
    entries = read_json(unit / "generation.json")["generations"][1:]
    expect("no image generation in this Codex thread's session record" in text and "attached no reference images" in text
           and "not this run's prompt" in text and [e["image_generation_calls"] for e in entries] == [1, 1, 1]
           and not any(e["candidate"] for e in entries), text)

    # Each run is recorded as soon as it ends; a killed batch keeps the run it was waiting on.
    def first_then_check():
        gen(rollout, _png((600, 900)), [adopted])
        return "done"

    def killed():
        gens = read_json(unit / "generation.json")["generations"]
        expect(gens[-2]["candidate"] and gens[-1]["error"].startswith("interrupted")
               and gens[-1]["image_generation_calls"] == 1 and gens[-1]["batch"] == gens[-2]["batch"], str(gens[-2:]))
        return None

    batch(["generate", "T003", "--from-art", "--batch", "3"], [first_then_check, killed])
    gens = read_json(unit / "generation.json")["generations"]
    expect(len(gens) == 6 and gens[-1]["error"].startswith("interrupted"), str(gens[-2:]))

    # Two generating commands in one thread, or two batches of one owner, are refused.
    import fcntl
    record_key = hashlib.sha256(str((unit / "generation.json").resolve()).encode()).hexdigest()[:16]
    for name, busy in ((f"codex-{env['CODEX_THREAD_ID']}", "another dotomata command"),
                       (f"record-{record_key}", "another batch for unit 'T003'")):
        with open(Path(tempfile.gettempdir()) / f"dotomata-{name}.lock", "a+b") as held:
            fcntl.flock(held.fileno(), fcntl.LOCK_EX)
            _, text = batch(["generate", "T003", "--from-art"], [], 1)
        expect(busy in text and '"prompt"' not in text, text)

    project["generation"]["timeout_seconds"] = 1
    write_project(root, project)
    requests, text = batch(["generate", "T003", "--from-art", "--batch", "2"], [lambda: "SILENT"], 1)
    gens = read_json(unit / "generation.json")["generations"]
    # Candidate numbers 3 and up are free again (failed runs keep none), so the batch was 3-4 and stopped at 3.
    expect("no reply within 1 s" in text and len(requests) == 1 and len(gens) == 7
           and gens[-1]["image_generation_calls"] == 1 and gens[-1]["batch"] == "3-3", text)

    bg = source / "backgrounds/lake"
    bg.mkdir(parents=True)
    (bg / "background.json").write_text(json.dumps({"id": "lake", "layout": "backdrop", "design": "a blue lake"}))

    def duplicate():
        gen(rollout, sprite.read_bytes())
        return "done"

    requests, text = batch(["bg", "generate", "lake", "--batch", "2"], [duplicate, lambda: "done"], 1)
    expect("duplicate image" in text and "no image generation" in text and "total: 2 of 2" in text, text)
    for args, reason in [(["bg", "generate", "lake"], "cap"),
                         (["generate", "T003", "--from-art", "--note", "Nintendo"], "do not use game")]:
        _, text = batch(args, [], 1)
        expect(reason in text and '"prompt"' not in text, text)

    def bad_png():
        gen(rollout, b"not an image", [adopted])
        return "done"

    def ambiguous():
        for size in ((500, 750), (400, 600)):
            gen(rollout, _png(size), [adopted])
        return "done"

    project["generation"]["timeout_seconds"] = 540
    write_project(root, project)
    requests, text = batch(["generate", "T003", "--from-art", "--batch", "3"], [bad_png, ambiguous], 1)
    entries = read_json(unit / "generation.json")["generations"][-2:]
    expect(len(requests) == 2 and "not a PNG" in text and "ambiguous" in text
           and [e["image_generation_calls"] for e in entries] == [1, 2] and [e["batch"] for e in entries] == ["3-4"] * 2
           and not any(e["candidate"] for e in entries), text)

    # A bidi override in a note reaches the agent escaped, the rest of the prompt as written.
    requests, _ = batch(["generate", "T003", "--from-art", "--note", "Caf\u00e9 \u202eevil"], [lambda: "tool refused"], 1)
    raw = requests[0]["raw"]
    expect("Caf\u00e9" in raw and "\u202e" not in raw and "\\u202e" in raw, raw)
    # Without a terminal the command refuses before showing any request.
    no_tty = subprocess.run(cmd + ["generate", "T003", "--from-art"], env={**os.environ, **env}, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=30)
    expect(no_tty.returncode == 1 and "tty=true" in no_tty.stderr + no_tty.stdout and '"prompt"' not in no_tty.stdout,
           no_tty.stdout + no_tty.stderr)
    env["CODEX_THREAD_ID"] = ""
    _, text = batch(["generate", "T003", "--from-art"], [], 1)
    expect("CODEX_THREAD_ID" in text and '"prompt"' not in text, text)
    expect(not log.exists(), "the plugin ran codex exec")


TESTS = [
    ("Codex plugin: session-record images, provenance, references, incremental record, lock, timeout, "
     "duplicates and caps",
     lambda real_ctx, tmp: test_native(tmp, real_ctx.project)),
]
