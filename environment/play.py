#!/usr/bin/env python3
"""Play a BaBa level at the keyboard, and record every move.

    python environment/play.py                         # choose a level from the list
    python environment/play.py --level 03-push-rock     # one level
    python environment/play.py --level 03 --player ann  # a name for the recording
    python environment/play.py --replay recordings/<file>.jsonl   # step through a recording
    python environment/play.py --replay <file> --check  # re-run a recording and verify it, no display

Keys (one key, no Enter, in a Windows console; elsewhere type the key and press Enter):
    arrows or w a s d   move up / left / down / right
    space or .          wait a turn
    z or u              undo
    r                   restart the level
    q or Esc            quit
    ?                   help

The game is the same engine the Soar agent plays (environment/engine.py), so a human game and an agent run can be
compared turn by turn.

Recording (one file per game, in recordings/, JSON Lines, format "baba-play/1"):
    line 1   {"type": "session", "format": "baba-play/1", "level": ..., "level_text": ..., "player": ...,
              "started": ISO time, "engine": "environment/engine.py", "initial": <snapshot>}
    then     {"type": "move", "n": k, "action": "up"|"down"|"left"|"right"|"wait"|"undo"|"restart",
              "agent_action": the ^command action the Soar agent would send for it (wait -> idle, as in adapter.py),
              "turn": turn after, "status": playing|won|no-you, "accepted": true|false, "ms": thinking time in ms,
              "events": engine events (moves, pushes, transforms, destructions, rule changes),
              "rules_before": [...], "rules_after": [...], "state": <snapshot after the move>}
    last     {"type": "end", "result": won|quit|no-you, "moves": k, "turns": t, "solution": "rrdl..." (u/d/l/r/w
              letters of the moves that led to the final state, with undone moves removed), "actions": [...],
              "seconds": total time}
    snapshot {"turn": t, "status": s, "rules": ["BOT IS YOU", ...],
              "objects": [{"id", "kind", "word", "x", "y", "dir", "props": [...]}, ...], "grid": [row strings]}

The "solution" string can be replayed with engine.play(level, solution); the move lines give, for each step, the
state the player saw, what they chose and what followed, for analysis or as an instruction trace for a Soar agent.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from environment.engine import Engine, load_level, WON, NO_YOU, SUFFIX_OF  # noqa: E402

LEVELS = HERE / "levels"
RECORDINGS = HERE.parent / "recordings"
FORMAT = "baba-play/1"
AGENT_ACTION = {"up": "up", "down": "down", "left": "left", "right": "right", "wait": "idle",
                "undo": "undo", "restart": "restart"}
LETTER = {"up": "u", "down": "d", "left": "l", "right": "r", "wait": "w"}

KEYS = {"w": "up", "a": "left", "s": "down", "d": "right", "k": "up", "h": "left", "j": "down", "l": "right",
        " ": "wait", ".": "wait", "z": "undo", "u": "undo", "r": "restart", "q": "quit", "\x1b": "quit", "?": "help"}
HELP = "arrows/wasd move, space wait, z undo, r restart, q quit"


# ---------------------------------------------------------------- levels

def level_files() -> list[Path]:
    return sorted(LEVELS.glob("*.txt"))


def find_level(name: str) -> Path:
    exact = LEVELS / f"{name}.txt"
    if exact.is_file():
        return exact
    hits = [p for p in level_files() if p.stem.startswith(name) or name in p.stem]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit(f"no single level matches {name!r}: " + ", ".join(p.stem for p in hits or level_files()))


def level_header(path: Path) -> dict:
    """The '# key: value' lines at the top of a level file (title, hint, par...)."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") and ":" in line:
            k, v = line[1:].split(":", 1)
            out[k.strip()] = v.strip()
    return out


# ---------------------------------------------------------------- snapshots

def snapshot(eng: Engine) -> dict:
    s = eng.state
    objs = []
    for o in sorted(s.objects.values(), key=lambda o: o.id):
        objs.append({"id": o.id, "kind": o.kind, "word": o.word, "x": o.x, "y": o.y, "dir": o.dir,
                     "props": sorted(eng.props(o))})
    return {"turn": s.turn, "status": s.status, "rules": [str(r) for r in eng.rules], "objects": objs,
            "grid": grid_lines(eng)}


GLYPH = {"bot": "B", "wall": "#", "rock": "o", "flag": "F", "water": "~", "lava": "%", "skull": "X", "key": "k",
         "tile": "_", "gem": "*"}
WORD_GLYPH = {"IS": "=", "AND": "&"}


def glyph(o) -> str:
    if o.is_text:
        return WORD_GLYPH.get(o.word, o.word[0].lower())
    return GLYPH.get(o.kind, "?")


def grid_lines(eng: Engine) -> list[str]:
    """One character a cell: a YOU thing if one is there, else a word, else the newest thing (a word tile is a lowercase letter, IS '=', AND '&')."""
    s = eng.state
    rows = []
    for y in range(s.height):
        row = ""
        for x in range(s.width):
            here = sorted(s.at(x, y), key=lambda o: ("YOU" not in eng.props(o), not o.is_text, -o.id))
            row += glyph(here[0]) if here else "."
        rows.append(row)
    return rows


def legend(eng: Engine) -> list[str]:
    seen = {}
    for o in eng.state.objects.values():
        seen[glyph(o) + ("w" if o.is_text else "")] = (glyph(o), o.word if o.is_text else o.kind, o.is_text)
    things = sorted(f"{g} {n}" for g, n, t in seen.values() if not t)
    words = sorted(f"{g} {n}" for g, n, t in seen.values() if t)
    return [("things: " + ", ".join(things)) if things else "", ("words:  " + ", ".join(words)) if words else ""]


# ---------------------------------------------------------------- display

def clear():
    if sys.stdout.isatty():
        os.system("cls" if os.name == "nt" else "clear")


def show(eng: Engine, title: str, header: dict, note: str = "", moves: int = 0):
    clear()
    s = eng.state
    print(f"{title}    turn {s.turn}   moves {moves}" + (f"   par {header['par']}" if "par" in header else ""))
    if "hint" in header:
        print(f"hint: {header['hint']}")
    print()
    for row in grid_lines(eng):
        print("   " + " ".join(row))
    print()
    for line in legend(eng):
        if line:
            print(line)
    you = [o for o in eng.state.objects.values() if "YOU" in eng.props(o)]
    print("rules:  " + ("; ".join(str(r) for r in eng.rules) or "(none)"))
    print("you:    " + (", ".join(f"{o.kind} at ({o.x},{o.y})" for o in you) or "nothing is YOU (undo or restart)"))
    if note:
        print(note)
    print(HELP)


# ---------------------------------------------------------------- keys

def read_key(line_mode: bool) -> str:
    if line_mode or os.name != "nt" or not sys.stdin.isatty():
        try:
            text = input("> ").strip().lower()
        except EOFError:
            return "quit"
        if text in ("up", "down", "left", "right", "wait", "undo", "restart", "quit", "help"):
            return text
        return KEYS.get(text[:1], "") if text else "wait"
    import msvcrt
    ch = msvcrt.getwch()
    if ch in ("\x00", "\xe0"):
        return {"H": "up", "P": "down", "K": "left", "M": "right"}.get(msvcrt.getwch(), "")
    return KEYS.get(ch.lower(), "")


# ---------------------------------------------------------------- recording

class Recorder:
    def __init__(self, path: Path | None, level: Path, player: str, eng: Engine):
        self.path = path
        self.f = None
        self.actions: list[str] = []
        self.kept: list[str] = []  # moves leading to the current state (undo pops, restart clears)
        self.stack: list[list[str]] = []
        self.t0 = time.time()
        self.last = time.time()
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.f = path.open("w", encoding="utf-8", newline="\n")
            self.write({"type": "session", "format": FORMAT, "level": level.stem,
                        "level_text": level.read_text(encoding="utf-8"), "player": player,
                        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "engine": "environment/engine.py", "initial": snapshot(eng)})

    def write(self, rec: dict):
        if self.f:
            self.f.write(json.dumps(rec) + "\n")
            self.f.flush()

    def move(self, action: str, eng: Engine, rules_before: list[str], accepted: bool):
        now = time.time()
        ms = int((now - self.last) * 1000)
        self.last = now
        self.actions.append(action)
        if accepted:
            if action == "undo":
                self.kept = self.stack.pop() if self.stack else []
            else:
                self.stack.append(list(self.kept))
                self.kept = [] if action == "restart" else self.kept + [LETTER[action]]
        self.write({"type": "move", "n": len(self.actions), "action": action, "agent_action": AGENT_ACTION[action],
                    "turn": eng.state.turn, "status": eng.state.status, "accepted": accepted, "ms": ms,
                    "events": eng.events, "rules_before": rules_before, "rules_after": [str(r) for r in eng.rules],
                    "state": snapshot(eng)})

    def end(self, result: str, eng: Engine):
        self.write({"type": "end", "result": result, "moves": len(self.actions), "turns": eng.state.turn,
                    "solution": "".join(self.kept), "actions": self.actions,
                    "seconds": round(time.time() - self.t0, 1)})
        if self.f:
            self.f.close()


# ---------------------------------------------------------------- play

def choose_level() -> Path:
    files = level_files()
    for i, p in enumerate(files, 1):
        h = level_header(p)
        print(f"{i:2}. {p.stem:20} {h.get('title', '')}")
    while True:
        try:
            text = input("level number or name: ").strip()
        except EOFError:
            raise SystemExit(0)
        if text.isdigit() and 1 <= int(text) <= len(files):
            return files[int(text) - 1]
        if text:
            return find_level(text)


def play(level: Path, player: str, record: bool, line_mode: bool) -> dict:
    eng = Engine(level)
    header = level_header(level)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = RECORDINGS / f"{level.stem}--{player}--{stamp}.jsonl" if record else None
    rec = Recorder(path, level, player, eng)
    note = f"recording to {path.relative_to(HERE.parent)}" if path else "not recording"
    while True:
        show(eng, level.stem, header, note, len(rec.actions))
        if eng.state.status == WON:
            print("\nYou win! (r restart, z undo, q quit)")
        key = read_key(line_mode)
        if key == "quit":
            result = "won" if eng.state.status == WON else ("no-you" if eng.state.status == NO_YOU else "quit")
            rec.end(result, eng)
            return {"level": level.stem, "result": result, "moves": len(rec.actions), "solution": "".join(rec.kept),
                    "recording": str(path) if path else None}
        if key == "help":
            note = HELP
            continue
        if not key:
            note = "unknown key: " + HELP
            continue
        if eng.state.status == WON and key not in ("undo", "restart"):
            note = "the level is won: z undo, r restart, q quit"
            continue
        before = [str(r) for r in eng.rules]
        eng.step(key)
        accepted = eng.last_action_status == "complete"
        rec.move(key, eng, before, accepted)
        note = "" if accepted else f"{key} not possible"
        if eng.state.status == NO_YOU:
            note = "nothing is YOU: undo (z) or restart (r)"


# ---------------------------------------------------------------- replay

def replay(path: Path, check: bool, delay: float) -> int:
    lines = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    head = lines[0]
    if head.get("format") != FORMAT:
        raise SystemExit(f"{path}: not a {FORMAT} recording")
    from environment.engine import parse_level
    eng = Engine(parse_level(head["level_text"], head["level"]))
    bad = 0
    for rec in lines[1:]:
        if rec["type"] != "move":
            continue
        eng.step(rec["action"])
        if snapshot(eng)["objects"] != rec["state"]["objects"] or eng.state.status != rec["status"]:
            bad += 1
            print(f"move {rec['n']} ({rec['action']}): the engine now gives a different state than recorded")
        if not check:
            show(eng, f"{head['level']} (replay of {head['player']})", {}, f"move {rec['n']}: {rec['action']}", rec["n"])
            time.sleep(delay)
    end = next((r for r in lines if r["type"] == "end"), None)
    print(f"{path.name}: {sum(1 for r in lines if r['type'] == 'move')} moves, final status {eng.state.status}"
          + (f", recorded result {end['result']}, solution {end['solution']}" if end else ", no end line")
          + (f"; {bad} mismatch(es)" if bad else "; matches the engine"))
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--level", help="level name or prefix (default: choose from a list)")
    ap.add_argument("--player", default=os.environ.get("BABA_PLAYER", "human"), help="name stored in the recording")
    ap.add_argument("--no-record", action="store_true", help="play without writing a recording")
    ap.add_argument("--line", action="store_true", help="read a key and Enter (for consoles without single keys)")
    ap.add_argument("--replay", type=Path, help="show a recording move by move")
    ap.add_argument("--check", action="store_true", help="with --replay: verify only, no display")
    ap.add_argument("--delay", type=float, default=0.4, help="with --replay: seconds between moves")
    a = ap.parse_args(argv)
    if a.replay:
        return replay(a.replay, a.check, a.delay)
    level = find_level(a.level) if a.level else choose_level()
    out = play(level, a.player, not a.no_record, a.line)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
