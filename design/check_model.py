"""Model agreement check (spec T-6, for the design): play each level's recorded solution, and random
moves, in both the engine and the WorldSpec model (design/baba-spec.py), and compare after every turn.

    python design/check_model.py [--random N] [level-stem ...]

Compared after each turn: the multiset of (kind, word, x, y) of the live objects, the rules, and
the status (won / playing / no-you). Object ids are not compared: a transformed thing is a new
object in the engine and the same object in the model (A-7).
"""
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".dependencies" / "agentgen" / "worldgen"))
import worldspec_py as ws  # noqa: E402
from design.make_world import world_text  # noqa: E402
from environment.engine import Engine, load_level  # noqa: E402

LETTER = {"u": "up", "d": "down", "l": "left", "r": "right", "w": "idle"}


def model_view(t, st):
    v = ws.view(t, st)
    cells = {o["handle"]: o for o in st.objs if o["type"] == "cell"}
    objs = Counter()
    for n, (h, c) in [(n, a) for n, a in st.rels if n == "at"]:
        if h.startswith("ph-"):
            continue
        p = dict(st.obj(h)["props"])
        if p["gone"]["sym"] == "yes":
            continue
        cp = dict(cells[c]["props"])
        word = p["word"]["sym"]
        objs[(p["kind"]["sym"], None if word == "none" else word, cp["x"]["int"], cp["y"]["int"])] += 1
    rules = set()
    for n, a in v.rels:
        if n == "rule":
            wn, wc = (dict(st.obj(h)["props"])["word"]["sym"] for h in a)
            if wn != "text":
                rules.add((wn, wc))
    status = "won" if ws.goal_met(t, st) else "no-you" if ws.failed(t, st) else "playing"
    return objs, rules, status


def engine_view(e):
    objs = Counter((o.kind, o.word.lower() if o.word else None, o.x, o.y) for o in e.state.objects.values())
    rules = {(r.subject.lower(), r.complement.lower()) for r in e.rules}
    return objs, rules, e.state.status


def play(t, path, moves):
    level = load_level(path)
    st = ws.initial(t, world_text(level))
    e = Engine(level)
    for n, m in enumerate(moves, 1):
        if e.state.status in ("won", "no-you"):
            break
        a = LETTER.get(m, m)
        e.step("wait" if a == "idle" else a)
        for op in (a, "resolve", "settle"):
            st = ws.apply_op(t, st, op, [])
        mv, ev = model_view(t, st), engine_view(e)
        if mv != ev:
            what = []
            if mv[0] != ev[0]:
                what.append(f"objects model-only {sorted((mv[0] - ev[0]).elements())} engine-only {sorted((ev[0] - mv[0]).elements())}")
            if mv[1] != ev[1]:
                what.append(f"rules model {sorted(mv[1])} engine {sorted(ev[1])}")
            if mv[2] != ev[2]:
                what.append(f"status model {mv[2]} engine {ev[2]}")
            return f"turn {n} ({a}): " + "; ".join(what)
    return None


def main(argv):
    t = ws.load_task(str(ROOT / "design" / "baba-spec.py"))
    nrand = 0
    if len(argv) > 1 and argv[1] == "--random":
        nrand = int(argv[2]); argv = argv[2:]
    stems = argv[1:]
    bad = 0
    for p in sorted((ROOT / "environment" / "levels").glob("*.txt")):
        if stems and p.stem not in stems:
            continue
        sol = load_level(p).meta.get("solution", "")
        err = play(t, p, list(sol))
        won = None
        if err is None:
            level = load_level(p)
            st = ws.initial(t, world_text(level))
            for a in sol:
                for op in (LETTER[a], "resolve", "settle"):
                    st = ws.apply_op(t, st, op, [])
            won = ws.goal_met(t, st)
        print(f"{p.stem}: solution {'agrees' if err is None else 'DISAGREES: ' + err}" + ("" if err else f", model goal {won}"))
        bad += err is not None or not won
        rng = random.Random(p.stem)
        for k in range(nrand):
            moves = [rng.choice("udlrw") for _ in range(30)]
            err = play(t, p, moves)
            if err:
                print(f"   random {k} ({''.join(moves)}): {err}")
                bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
