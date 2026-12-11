"""Breadth-first solver for small levels: a test oracle, not part of the agent.

It finds a shortest winning action sequence (over up/down/left/right/wait),
which the level tests use to check that every level is solvable, that its
recorded solution works, and how hard it is. It is never projected onto the
input link.

    python environment/solver.py environment/levels/01-first-steps.txt
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from environment.engine import WON, Engine, Level, load_level

MOVES = ("up", "down", "left", "right", "wait")
LETTER = {"up": "u", "down": "d", "left": "l", "right": "r", "wait": "w"}


def state_key(engine: Engine) -> tuple:
    return tuple(
        sorted(
            (o.kind, o.word or "", o.x, o.y, o.dir if "MOVE" in engine.props(o) else "")
            for o in engine.state.objects.values()
        )
    )


def solve(level: Level | str | Path, max_states: int = 200_000, use_wait: bool = False) -> str | None:
    """A shortest solution as a u/d/l/r/w string, or None if none was found."""
    start = Engine(level)
    start.history = []
    if start.state.status == WON:
        return ""
    moves = MOVES if use_wait else MOVES[:4]
    seen = {state_key(start)}
    queue = deque([(start, "")])
    while queue:
        engine, path = queue.popleft()
        for m in moves:
            nxt = engine.copy(with_history=False)  # look-ahead needs no undo
            nxt.step(m)
            if nxt.state.status == WON:
                return path + LETTER[m]
            key = state_key(nxt)
            if key in seen:
                continue
            seen.add(key)
            if len(seen) > max_states:
                return None
            queue.append((nxt, path + LETTER[m]))
    return None


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        lvl = load_level(arg)
        sol = solve(lvl, use_wait="MOVE" in Path(arg).read_text())
        print(f"{Path(arg).name}: {sol!r} ({len(sol) if sol is not None else '-'} moves)", flush=True)
