#!/usr/bin/env python3
"""Deterministic test runner invoked by scripts/check.py (gate 5).

Stage 1 contents: the engine/level/adapter unit tests and the live-Soar
interface smoke test. Agent scenario tests join here at stage 5.

    python scripts/soar_env.py python tests/run_tests.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUITES = ["test_engine.py", "smoke_soar.py"]


def main() -> int:
    failed = []
    for suite in SUITES:
        print(f"[run_tests] {suite}", flush=True)
        if subprocess.run([sys.executable, str(HERE / suite)]).returncode != 0:
            failed.append(suite)
    print(f"[run_tests] {'OK' if not failed else 'FAILED: ' + ', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
