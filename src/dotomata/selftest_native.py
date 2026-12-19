"""Exercise the Codex plugin through its prompt/acknowledgement protocol, without generating images."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from .common import read_json, sha256_file
from .selftest import expect, fake_codex_env, run_cli, write_project
from .selftest_art import art_fixture, art_tree


def test_native(tmp: Path, real: dict) -> None:
    root, project = art_tree(tmp.resolve(), real)
    # A banned term in the exec-only wrapper must never reach the native prompt or its checks.
    project["generation"]["tool_instruction"] = "Do not mention Nintendo."
    write_project(root, project)
    env, log, sprite, _ = fake_codex_env(tmp)
    env["CODEX_THREAD_ID"] = "test-thread"
    images = Path(env["CODEX_HOME"]) / "generated_images"
    folder = images / env["CODEX_THREAD_ID"]
    folder.mkdir(parents=True)
    art_fixture(folder / "old.png")
    (images / "other-thread").mkdir()
    source = root / project["paths"]["source"]
    out = root / project["paths"]["preview"]
    unit = source / "T003"
    art = unit / "art"
    cmd = [sys.executable, "-m", "dotomata._codex", "--root", str(root)]

    def batch(args, replies, expected=0):
        requests = []
        with subprocess.Popen(cmd + args, env={**os.environ, **env}, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as proc:
            for reply in replies:
                line = proc.stdout.readline()
                expect(line.startswith("{"), f"expected a prompt, got {line!r}")
                requests.append(json.loads(line))
                proc.stdin.write(reply() + "\n")
                proc.stdin.flush()
            stdout, stderr = proc.communicate(timeout=30)
            expect(proc.returncode == expected, f"{args}: {stdout}{stderr}")
        return requests, stdout + stderr

    def draw_card():
        art_fixture(folder / "new.png", (1020, 1530))
        return "done"

    def fail():
        art_fixture(images / "other-thread" / "foreign.png")
        return "tool refused"

    requests, text = batch(["art", "generate", "T003", "--batch", "2", "--variant", "a smile"], [fail, draw_card], 1)
    failed, card = read_json(art / "art_generation.json")["generations"]
    expect(failed["candidate"] is None and failed["error"] == "tool refused" and "total: 2 of 4" in text, text)
    expect(requests[0]["prompt"].endswith("For this candidate: a smile") and requests[1]["prompt"] == card["prompt"]
           and card["prompt"].startswith("Image: ") and requests[1]["references"] == [str(root / project["art"]["style_reference"])]
           and card["generator"] == "codex:image_gen" and card["model"] is None, str(requests))
    expect(card["candidate"] == "art_candidate_2.png" and (art / "art_batch_1-2.jpg").is_file()
           and card["output_sha256"] == sha256_file(folder / "new.png") == sha256_file(out / "T003/art" / card["candidate"]),
           str(card))
    result = run_cli(root, "art", "adopt", "T003", "--candidate", card["candidate"], "--note", "test")
    expect(result.returncode == 0, result.stderr)

    def draw_sprite():
        (folder / "sprite.png").write_bytes(sprite.read_bytes())
        return "done"

    requests, text = batch(["generate", "T003", "--from-art"], [draw_sprite])
    entry = read_json(unit / "generation.json")["generations"][0]
    expect(requests[0]["references"] == [str(art / card["candidate"])] and entry["reference"]["sha256"] == card["output_sha256"]
           and entry["measured_height"] == 15 and (out / "T003/batch_1-1.png").is_file(), text)

    bg = source / "backgrounds/lake"
    bg.mkdir(parents=True)
    (bg / "background.json").write_text(json.dumps({"id": "lake", "layout": "backdrop", "design": "a blue lake"}))

    def duplicate():
        (folder / "again.png").write_bytes(sprite.read_bytes())
        return "done"

    requests, text = batch(["bg", "generate", "lake", "--batch", "2"], [duplicate, lambda: "done"], 1)
    expect("duplicate image" in text and "no new PNG" in text and "total: 2 of 2" in text, text)
    for args, reason in [(["bg", "generate", "lake"], "cap"),
                         (["generate", "T003", "--from-art", "--note", "Nintendo"], "do not use game")]:
        _, text = batch(args, [], 1)
        expect(reason in text and '"prompt"' not in text, text)

    def bad_png():
        (folder / "broken.png").write_bytes(b"not an image")
        return "done"

    def ambiguous():
        for name in ("a.png", "b.png"):
            (folder / name).write_bytes(sprite.read_bytes())
        return "done"

    requests, text = batch(["generate", "T003", "--from-art", "--batch", "3"], [bad_png, ambiguous], 1)
    entries = read_json(unit / "generation.json")["generations"]
    expect(len(requests) == 2 and len(entries) == 3 and "cannot read generated PNG" in text
           and "ambiguous" in text and [e["image_generation_calls"] for e in entries] == [1, 1, 2]
           and not any(e["candidate"] for e in entries[1:]), text)
    env["CODEX_THREAD_ID"] = ""
    _, text = batch(["generate", "T003", "--from-art"], [], 1)
    expect("CODEX_THREAD_ID" in text and '"prompt"' not in text, text)
    expect(not log.exists(), "the plugin ran codex exec")


TESTS = [
    ("Codex plugin: fresh thread images, partial failure, references, variants, height, duplicates and caps",
     lambda real_ctx, tmp: test_native(tmp, real_ctx.project)),
]
