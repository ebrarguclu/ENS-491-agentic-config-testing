#!/usr/bin/env python3
"""Runs run_config.sh for many configurations, several at the same time.

  run_many.py <curl-copy> [<curl-copy> ...] -- <config.yaml> [<config.yaml> ...]

Each curl copy is a separate clone of curl-8_17_0 in which `autoreconf -fi` was run. One
configuration at a time is built and tested in each copy, so runs never share files.
curl's test servers pick free ports themselves. Every configuration runs the existing tests
and then, on the same build, the new tests in tests/generated/.

Prints one line per finished configuration. Exits non-zero if a build failed. A failed test
does not count as an error here: see results/<name>/summary.json.
"""

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def main():
    if "--" not in sys.argv:
        sys.exit(__doc__)
    split = sys.argv.index("--")
    copies, configs = sys.argv[1:split], sys.argv[split + 1:]
    jobs = max(2, (os.cpu_count() or 2) // len(copies))
    todo = queue.Queue()
    for config in configs:
        todo.put(config)
    failed, start = [], time.time()

    def worker(copy):
        env = dict(os.environ, CURL_DIR=str(Path(copy).resolve()), JOBS=str(jobs))
        while True:
            try:
                config = todo.get_nowait()
            except queue.Empty:
                return
            name = yaml.safe_load(Path(config).read_text())["name"]
            subprocess.run([str(ROOT / "scripts/run_config.sh"), "--new-tests",
                            str(ROOT / "tests/generated"), config], env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            line = f"[{(time.time() - start) / 60:5.1f} min] {name}: "
            try:
                s = json.loads((ROOT / "results" / name / "summary.json").read_text())
                new = json.loads((ROOT / "results" / f"{name}-with-new" / "summary.json").read_text())
                line += (f"{s['tests']['passed']} passed, {s['tests']['failed']} failed, "
                         f"{s['tests']['skipped']} skipped; new tests {new['tests']['passed']} passed, "
                         f"{new['tests']['failed']} failed; lines {s['coverage']['lines_covered']} -> "
                         f"{new['coverage']['lines_covered']}; not built as asked: "
                         f"{', '.join(s['built']['different_from_request']) or 'nothing'}")
            except (OSError, KeyError, TypeError) as e:
                failed.append(name)
                line += f"FAILED ({e!r})"
            print(line, flush=True)

    threads = [threading.Thread(target=worker, args=(c,)) for c in copies]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print(f"Done in {(time.time() - start) / 60:.0f} minutes. Failed builds: {', '.join(failed) or 'none'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
