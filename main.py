"""Sandbox entrypoint (Python 3.13, stdlib only, no network, no secrets).

Copies PREDICTED.json next to this file into the grader output directory
so the sealed scorer can read the bind receipt.  Deterministic: the same
input file always produces byte-identical output.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def main() -> int:
    here = Path(__file__).resolve().parent
    source = here / "PREDICTED.json"
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        out_dir = Path("/tmp/output")
        out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, out_dir / "PREDICTED.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
