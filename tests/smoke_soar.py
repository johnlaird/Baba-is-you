"""End-to-end smoke test: the bare test agent through the real Soar kernel.

    python scripts/soar_env.py python tests/smoke_soar.py

Asserts the ^io contract holds in a live run: every command is marked
complete, a win ends the episode through ^gameover with the agent halting
itself, a cap ends it the same way, and objects are added and removed as the
engine creates and destroys them.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environment.run import run  # noqa: E402

AGENT = ROOT / "environment" / "test-agent" / "baba-io.soar"


def main() -> int:
    failures = []

    won = run("01-first-steps", AGENT, max_moves=300, max_decisions=2000, srand=5)
    if won["status"] != "won" or won["stop_reason"] != "level won":
        failures.append(f"01-first-steps srand 5 should win: {won}")
    if set(won["statuses"]) != {"complete"} or won["errors"]:
        failures.append(f"01-first-steps: every command should be complete: {won}")
    if won["decisions"] > 2 * won["moves"] + 5:
        failures.append(f"01-first-steps: expected about two decisions per move: {won}")

    capped = run("07-sink", AGENT, max_moves=60, max_decisions=2000, srand=7)
    if capped["stop_reason"] != "max-moves (60) reached" or capped["moves"] != 60:
        failures.append(f"07-sink: cap should end the episode at 60 moves: {capped}")
    if capped["objects_removed"] == 0:
        failures.append(f"07-sink srand 7: expected the bot to sink (objects removed): {capped}")

    for f in failures:
        print("FAIL:", f)
    print("smoke_soar:", "OK" if not failures else f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
