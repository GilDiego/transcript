"""Prove a change works: lint, format check and tests. Any warning fails.

    python scripts/check.py

Run it with the Python that has the dev tools (`pip install -e ".[dev]"`). No network,
no video or model downloads.
"""

from __future__ import annotations

import subprocess
import sys

STEPS = (
    ("ruff", "check", "."),
    ("ruff", "format", "--check", "."),
    ("pytest", "-q"),
)


def main() -> int:
    for step in STEPS:
        print(f"$ {' '.join(step)}", flush=True)
        code = subprocess.run([sys.executable, "-m", *step]).returncode
        if code:
            return code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
