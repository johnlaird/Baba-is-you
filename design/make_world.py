"""Write the WorldSpec world file of a BaBa level (spec C-1 to C-3, A-11, A-12).

    python design/make_world.py environment/levels/01-first-steps.txt design/init.world
    python design/make_world.py --all design/worlds        # one world per level, for the model checks

The world is what the agent's internal model starts from:
  * one `cell` object per grid square (`c<x>-<y>`), and four phantom cells (`void-*`) that no move reaches;
  * one `item` object per environment object (`o<id>`, the engine's id), things and words alike, with
    kind (the noun, or `text` for a word), word, wclass, complement, solid, dir and gone;
  * four `direction` objects (up, down, left, right) with their opposite, and one `turn` object with the phase;
  * the static relations next(direction, from, to) and pattern(noun, and1, is, and2, complement) (A-12),
    and the varying relation at(item, cell).
The phantom words spell TEXT IS PUSH (S6: word tiles always have PUSH), and the phantom AND stands in the
pattern slots where a sentence has no AND (A-12).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from environment.engine import (DIRECTIONS, NOUN_WORDS, OPPOSITE, PROPERTIES, load_level,  # noqa: E402
                                state_from_level)

SOLID = ("STOP", "PUSH")


def cell(x, y):
    return f"c{x}-{y}"


def world_text(level) -> str:
    st = state_from_level(level)
    w, h = st.width, st.height
    objs, ids = [], {}

    def add(name, category, **attrs):
        ids[name] = len(objs) + 1
        objs.append((name, category, attrs))

    for y in range(h):
        for x in range(w):
            add(cell(x, y), "cell", x=x, y=y)
    for v in ("void-noun", "void-is", "void-prop", "void-and"):
        add(v, "cell", x=-1, y=-1)
    for d in ("up", "down", "left", "right"):
        add(d, "direction", heading=d, opposite=OPPOSITE[d])
    add("turn", "turn", phase="player")

    def item(name, kind, word, dir):
        if word is None:
            wclass, comp, solid, wv = "thing", "no", "no", "none"
        else:
            wclass = ("noun" if word in NOUN_WORDS or word == "TEXT" else
                      "property" if word in PROPERTIES else word.lower())
            comp = "yes" if wclass in ("noun", "property") else "no"
            solid = "yes" if word in SOLID else "no"
            wv = word.lower()
        add(name, "item", kind=kind, word=wv, wclass=wclass, complement=comp, solid=solid, dir=dir, gone="no")

    at = []
    for o in sorted(st.objects.values(), key=lambda o: o.id):
        name = f"o{o.id}"
        item(name, o.kind, o.word, o.dir)
        at.append((name, cell(o.x, o.y)))
    for name, word, c in (("ph-text", "TEXT", "void-noun"), ("ph-is", "IS", "void-is"),
                          ("ph-push", "PUSH", "void-prop"), ("ph-and", "AND", "void-and")):
        item(name, "text", word, "right")
        at.append((name, c))

    nxt = []
    for d, (dx, dy) in DIRECTIONS.items():
        for y in range(h):
            for x in range(w):
                if 0 <= x + dx < w and 0 <= y + dy < h:
                    nxt.append((d, cell(x, y), cell(x + dx, y + dy)))

    pat = [("void-noun", "void-and", "void-is", "void-and", "void-prop")]
    va = "void-and"
    for (dx, dy) in ((1, 0), (0, 1)):          # rows left to right, columns top to bottom
        for y in range(h):
            for x in range(w):
                def c(k):
                    xx, yy = x + k * dx, y + k * dy
                    return cell(xx, yy) if xx < w and yy < h else None
                if c(2): pat.append((c(0), va, c(1), va, c(2)))            # N IS C
                if c(4): pat.append((c(0), c(1), c(3), va, c(4)))          # N AND n IS C   (first noun)
                if c(4): pat.append((c(0), va, c(1), c(3), c(4)))          # N IS c AND C   (second complement)
                if c(6): pat.append((c(0), c(1), c(3), c(5), c(6)))        # N AND n IS c AND C

    out = []
    for name, category, attrs in objs:
        out.append(f"objid {ids[name]}\ncategory {category}\nname {name}\n" +
                   "".join(f"{k} {v}\n" for k, v in attrs.items()))
    def pred(n, tuples):
        return f"predicate {n}\n" + "".join(" ".join(str(ids[a]) for a in t) + "\n" for t in tuples)
    out += [pred("at", at), pred("next", nxt), pred("pattern", pat)]
    return "\n".join(out)


def main(argv):
    if argv[1] == "--all":
        outdir = Path(argv[2]); outdir.mkdir(parents=True, exist_ok=True)
        for p in sorted((ROOT / "environment" / "levels").glob("*.txt")):
            (outdir / f"{p.stem}.world").write_text(world_text(load_level(p)), newline="\n")
        return
    Path(argv[2]).write_text(world_text(load_level(argv[1])), newline="\n")


if __name__ == "__main__":
    main(sys.argv)
