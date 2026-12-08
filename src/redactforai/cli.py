"""Command line.

  redact setup                      download the model once (the only network action)
  redact clean FILE_OR_FOLDER ...   clean documents; output in ./redacted next to each source
  redact restore ANSWER --key KEY   put the real names back into an AI answer (file or - for stdin)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import documents, engine, offline
from .restore import restore


def main(argv=None):
    ap = argparse.ArgumentParser(prog="redact", description="Local anonymizer for Italian and English documents.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup", help="download the model (about 1.2 GB) once")
    c = sub.add_parser("clean", help="clean files or folders")
    c.add_argument("paths", nargs="+", type=Path)
    c.add_argument("--out", type=Path, help="output folder (default: 'redacted' next to each source)")
    r = sub.add_parser("restore", help="put the real names back")
    r.add_argument("answer", help="text file with the AI answer, or - for stdin")
    r.add_argument("--key", type=Path, required=True, help="the .key.json written by clean")
    a = ap.parse_args(argv)

    if a.cmd == "setup":
        if engine.model_ready():
            print(f"Model already in {engine.MODEL_DIR}")
            return 0
        print(f"Downloading {engine.MODEL_REPO} (revision {engine.MODEL_REVISION[:7]}) ...")
        print(f"Done: {engine.download_model()}")
        return 0

    offline.install()  # from here on, nothing can go online
    if a.cmd == "restore":
        text = sys.stdin.read() if a.answer == "-" else Path(a.answer).read_text(encoding="utf-8")
        out, n = restore(text, json.loads(a.key.read_text(encoding="utf-8"))["key"])
        sys.stdout.write(out)
        print(f"\n[{n} placeholders restored]", file=sys.stderr)
        return 0

    try:
        model_fn = engine.load_model()
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 2
    failed = 0
    for p in a.paths:
        t = time.time()
        if p.is_dir():
            results, errors = documents.clean_folder(p, model_fn, a.out)
            for r in results:
                print(f"ok   {r.source} -> {r.output}  ({len(r.key)} replaced)")
            for f, err in errors:
                print(f"FAIL {f}: {err}", file=sys.stderr)
            failed += len(errors)
        else:
            try:
                r = documents.clean_file(p, model_fn, a.out)
                print(f"ok   {r.source} -> {r.output}  ({len(r.key)} replaced, {time.time() - t:.1f} s)")
            except Exception as e:
                print(f"FAIL {p}: {e}", file=sys.stderr)
                failed += 1
    print(f"Network: {len(offline.attempts)} connections attempted and blocked; "
          f"open internet sockets now: {len(offline.os_check())}. Keys are in the _private folders: keep them safe.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
