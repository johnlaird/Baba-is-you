"""A small, deterministic rule-pushing puzzle engine (tier 1).

Pure Python, no dependencies. It implements the mechanics of the rule-as-object
puzzle genre with an original object vocabulary and original levels. Nothing
here is copied from the commercial game or from any clone.

Tier 1 covers: IS and AND; the properties YOU, WIN, STOP, PUSH, DEFEAT, SINK,
HOT, MELT and MOVE; noun-is-noun transforms (`ROCK IS FLAG`) and the
self-protecting `X IS X`; text that is always PUSH; win and no-YOU detection.

Turn order, one action per turn (`up | down | left | right | wait`):

1. Every YOU object tries to step in the action's direction (not on `wait`).
2. Every MOVE object steps in its facing direction; a blocked mover turns
   around and tries once more.
3. Rules are re-parsed, transforms applied, and rules re-parsed again.
4. Per cell: SINK, then DEFEAT, then HOT/MELT destruction.
5. Win check: a YOU object sharing a cell with a WIN object.

`undo` and `restart` are meta-actions: they do not advance a turn of the world,
they replace the current state.

Design choices that differ from, or simplify, the commercial game are listed in
`environment/INTERFACE.md` section 1 ("Acceptance test versus domain rules").
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------

#: Thing kinds, written lowercase in level files. Each has a noun word.
NOUNS = ("bot", "wall", "rock", "flag", "water", "lava", "skull", "key", "tile", "gem")

#: Properties in tier 1, written uppercase in level files.
PROPERTIES = ("YOU", "WIN", "STOP", "PUSH", "DEFEAT", "SINK", "HOT", "MELT", "MOVE")

#: Operators in tier 1.
OPERATORS = ("IS", "AND")

NOUN_WORDS = tuple(n.upper() for n in NOUNS)
WORDS = NOUN_WORDS + OPERATORS + PROPERTIES

DIRECTIONS = {
    "up": (0, -1),
    "down": (0, 1),
    "left": (-1, 0),
    "right": (1, 0),
}
DIR_SUFFIX = {"u": "up", "d": "down", "l": "left", "r": "right"}
SUFFIX_OF = {v: k for k, v in DIR_SUFFIX.items()}
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}

ACTIONS = ("up", "down", "left", "right", "wait", "undo", "restart")

#: Status values reported by the engine.
PLAYING, WON, NO_YOU = "playing", "won", "no-you"


def word_category(word: str) -> str:
    if word in NOUN_WORDS:
        return "noun"
    if word in OPERATORS:
        return "operator"
    if word in PROPERTIES:
        return "property"
    raise ValueError(f"unknown word {word!r}")


# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------


@dataclass
class Obj:
    """One object in the level: a thing, or a text tile carrying a word."""

    id: int
    kind: str  # a noun ("bot", "rock", ...) or "text"
    x: int
    y: int
    dir: str = "right"
    word: str | None = None  # set only when kind == "text"

    @property
    def is_text(self) -> bool:
        return self.kind == "text"

    @property
    def noun(self) -> str:
        """The noun a rule's subject must name to affect this object."""
        return "TEXT" if self.is_text else self.kind.upper()


@dataclass(frozen=True)
class Rule:
    """`subject IS complement`, with the ids of the three text tiles."""

    subject: str  # a noun word, e.g. "BOT"
    complement: str  # a property or noun word, e.g. "YOU" or "ROCK"
    orientation: str  # "horizontal" | "vertical"
    subject_id: int
    verb_id: int
    complement_id: int

    @property
    def is_transform(self) -> bool:
        return self.complement in NOUN_WORDS

    def __str__(self) -> str:
        return f"{self.subject} IS {self.complement}"


@dataclass
class State:
    width: int
    height: int
    objects: dict[int, Obj] = field(default_factory=dict)
    next_id: int = 1
    turn: int = 0
    status: str = PLAYING

    def at(self, x: int, y: int) -> list[Obj]:
        return [o for o in self.objects.values() if o.x == x and o.y == y]

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def add(self, kind: str, x: int, y: int, dir: str = "right", word: str | None = None) -> Obj:
        obj = Obj(self.next_id, kind, x, y, dir, word)
        self.objects[obj.id] = obj
        self.next_id += 1
        return obj


def _copy_state(state: State) -> State:
    return State(
        state.width,
        state.height,
        {i: Obj(o.id, o.kind, o.x, o.y, o.dir, o.word) for i, o in state.objects.items()},
        state.next_id,
        state.turn,
        state.status,
    )


# --------------------------------------------------------------------------
# Level files
# --------------------------------------------------------------------------
#
# A level is a grid of whitespace-separated tokens, one per cell:
#
#   .            empty
#   bot          a thing (lowercase noun), facing right
#   bot:u        a thing facing up (u, d, l, r)
#   BOT IS YOU   text tiles (uppercase words)
#   rock+water   several objects stacked in one cell, joined by '+'
#
# Lines starting with '#' are header fields ("# name: ...") or comments.
# Every row must have the same number of tokens.


@dataclass
class Level:
    name: str
    grid: list[list[str]]
    meta: dict[str, str]

    @property
    def width(self) -> int:
        return len(self.grid[0])

    @property
    def height(self) -> int:
        return len(self.grid)


def parse_level(text: str, name: str = "level") -> Level:
    meta: dict[str, str] = {}
    rows: list[list[str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            body = line.lstrip("#").strip()
            if ":" in body:
                key, _, value = body.partition(":")
                meta[key.strip().lower()] = value.strip()
            continue
        rows.append(line.split())
    if not rows:
        raise ValueError(f"level {name!r} has no grid")
    width = len(rows[0])
    for i, row in enumerate(rows):
        if len(row) != width:
            raise ValueError(f"level {name!r}: row {i} has {len(row)} cells, expected {width}")
    return Level(meta.get("name", name), rows, meta)


def load_level(path: str | Path) -> Level:
    path = Path(path)
    return parse_level(path.read_text(encoding="utf-8"), path.stem)


def _parse_token(token: str) -> list[tuple[str, str, str | None]]:
    """A cell token -> [(kind, dir, word)]."""
    if token == ".":
        return []
    out = []
    for part in token.split("+"):
        name, _, suffix = part.partition(":")
        dir = DIR_SUFFIX.get(suffix, "right") if suffix else "right"
        if suffix and suffix not in DIR_SUFFIX:
            raise ValueError(f"bad direction suffix in {part!r}")
        if name.isupper():
            word_category(name)  # raises on an unknown word
            out.append(("text", dir, name))
        elif name in NOUNS:
            out.append((name, dir, None))
        else:
            raise ValueError(f"unknown token {part!r}")
    return out


def state_from_level(level: Level) -> State:
    state = State(level.width, level.height)
    for y, row in enumerate(level.grid):
        for x, token in enumerate(row):
            for kind, dir, word in _parse_token(token):
                state.add(kind, x, y, dir, word)
    return state


# --------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------


def _word_at(state: State, x: int, y: int) -> Obj | None:
    """The text tile that speaks for a cell: the lowest-id text there."""
    texts = [o for o in state.at(x, y) if o.is_text]
    return min(texts, key=lambda o: o.id) if texts else None


def _parse_line(cells: list[Obj | None], orientation: str) -> set[Rule]:
    """Parse one row or column, read left to right or top to bottom.

    Grammar: NOUN (AND NOUN)* IS TERM (AND TERM)*, where TERM is a noun or a
    property. A parse is attempted from every noun, so `A IS B IS C` yields
    both `A IS B` and `B IS C`.
    """
    rules: set[Rule] = set()
    n = len(cells)

    def word(i: int) -> str | None:
        return cells[i].word if 0 <= i < n and cells[i] is not None else None

    for start in range(n):
        if word(start) not in NOUN_WORDS:
            continue
        subjects = [cells[start]]
        i = start + 1
        while word(i) == "AND" and word(i + 1) in NOUN_WORDS:
            subjects.append(cells[i + 1])
            i += 2
        if word(i) != "IS":
            continue
        verb = cells[i]
        i += 1
        complements = []
        if word(i) in NOUN_WORDS or word(i) in PROPERTIES:
            complements.append(cells[i])
            i += 1
            while word(i) == "AND" and (word(i + 1) in NOUN_WORDS or word(i + 1) in PROPERTIES):
                complements.append(cells[i + 1])
                i += 2
        for s in subjects:
            for c in complements:
                rules.add(Rule(s.word, c.word, orientation, s.id, verb.id, c.id))
    return rules


def parse_rules(state: State) -> list[Rule]:
    rules: set[Rule] = set()
    for y in range(state.height):
        rules |= _parse_line([_word_at(state, x, y) for x in range(state.width)], "horizontal")
    for x in range(state.width):
        rules |= _parse_line([_word_at(state, x, y) for y in range(state.height)], "vertical")
    return sorted(rules, key=lambda r: (r.subject_id, r.verb_id, r.complement_id))


def properties_of(obj: Obj, rules: list[Rule]) -> set[str]:
    props = {r.complement for r in rules if r.subject == obj.noun and r.complement in PROPERTIES}
    if obj.is_text:
        props.add("PUSH")  # text is always pushable
    return props


# --------------------------------------------------------------------------
# The engine
# --------------------------------------------------------------------------


class Engine:
    """One level, played turn by turn.

    `reset(level)`, `step(action)`, `copy()` for look-ahead, `render()`.
    """

    def __init__(self, level: Level | str | Path | None = None) -> None:
        self.level: Level | None = None
        self.state: State | None = None
        self.rules: list[Rule] = []
        self._props: dict[str, frozenset[str]] = {}
        self.history: list[State] = []
        self.events: list[dict] = []
        self.last_action: str | None = None
        self.last_action_status: str = "none"  # complete | failed | none
        if level is not None:
            self.reset(level)

    # -- lifecycle -----------------------------------------------------

    def reset(self, level: Level | str | Path) -> State:
        if not isinstance(level, Level):
            level = load_level(level)
        self.level = level
        self.state = state_from_level(level)
        self.history = []
        self.events = []
        self.last_action = None
        self.last_action_status = "none"
        self._refresh()
        return self.state

    def copy(self, with_history: bool = True) -> "Engine":
        """An independent copy for look-ahead. The level is shared (it is
        never mutated); the state and, optionally, the undo history are not."""
        new = Engine.__new__(Engine)
        new.level = self.level
        new.state = _copy_state(self.state)
        new.rules = list(self.rules)
        new._props = dict(self._props)
        new.history = [_copy_state(h) for h in self.history] if with_history else []
        new.events = []
        new.last_action = self.last_action
        new.last_action_status = self.last_action_status
        return new

    # -- queries -------------------------------------------------------

    @property
    def done(self) -> bool:
        return self.state.status == WON

    def props(self, obj: Obj) -> frozenset[str]:
        props = self._props.get(obj.noun)
        if props is None:
            props = self._props[obj.noun] = frozenset(properties_of(obj, self.rules))
        return props

    def with_prop(self, prop: str) -> list[Obj]:
        return [o for o in self.state.objects.values() if prop in self.props(o)]

    # -- stepping ------------------------------------------------------

    def step(self, action: str) -> tuple[State, str, list[dict]]:
        """Apply one action. Returns (state, status, events).

        Every movement action and `wait` is accepted, including a move that
        is blocked: the world still advances a turn. `undo` with no history is
        the one action the engine rejects (`last_action_status == "failed"`).
        Stepping after a win is also rejected.
        """
        if action not in ACTIONS:
            raise ValueError(f"unknown action {action!r}; expected one of {ACTIONS}")
        self.events = []
        self.last_action = action

        if action == "undo":
            if not self.history:
                self.last_action_status = "failed"
                return self.state, self.state.status, self.events
            self.state = self.history.pop()
            self._refresh()
            self.events.append({"event": "undo"})
            self.last_action_status = "complete"
            return self.state, self.state.status, self.events

        if action == "restart":
            self.history.append(_copy_state(self.state))
            self.state = state_from_level(self.level)
            self._refresh()
            self.events.append({"event": "restart"})
            self.last_action_status = "complete"
            return self.state, self.state.status, self.events

        if self.state.status == WON:
            self.last_action_status = "failed"
            return self.state, self.state.status, self.events

        self.history.append(_copy_state(self.state))
        self.state.turn += 1

        # 1. YOU moves
        if action in DIRECTIONS:
            for obj in sorted(self.with_prop("YOU"), key=lambda o: o.id):
                if obj.id in self.state.objects:
                    obj.dir = action
                    self._try_move(obj, action)

        # 2. MOVE movers
        for obj in sorted(self.with_prop("MOVE"), key=lambda o: o.id):
            if obj.id not in self.state.objects:
                continue
            if not self._try_move(obj, obj.dir):
                obj.dir = OPPOSITE[obj.dir]
                self.events.append({"event": "turned", "id": obj.id, "dir": obj.dir})
                self._try_move(obj, obj.dir)

        # 3. rules, transforms, rules
        self._update_rules()
        if self._transform():
            self._update_rules()

        # 4. interactions
        self._interact()

        # 5. status
        self._update_status()
        self.last_action_status = "complete"
        return self.state, self.state.status, self.events

    # -- internals -----------------------------------------------------

    def _refresh(self) -> None:
        self.rules = parse_rules(self.state)
        self._props = {}
        self._update_status()

    def _update_rules(self) -> None:
        old = set(self.rules)
        self.rules = parse_rules(self.state)
        self._props = {}
        new = set(self.rules)
        for r in sorted(new - old, key=str):
            self.events.append({"event": "rule-formed", "rule": str(r)})
        for r in sorted(old - new, key=str):
            self.events.append({"event": "rule-broken", "rule": str(r)})

    def _can_move(self, obj: Obj, dir: str, seen: frozenset = frozenset()) -> bool:
        dx, dy = DIRECTIONS[dir]
        nx, ny = obj.x + dx, obj.y + dy
        if not self.state.in_bounds(nx, ny):
            return False
        for other in self.state.at(nx, ny):
            if other.id in seen:
                return False
            props = self.props(other)
            if "PUSH" in props:
                if not self._can_move(other, dir, seen | {obj.id}):
                    return False
            elif "STOP" in props:
                return False
        return True

    def _try_move(self, obj: Obj, dir: str) -> bool:
        if not self._can_move(obj, dir):
            return False
        self._push_and_move(obj, dir)
        return True

    def _push_and_move(self, obj: Obj, dir: str) -> None:
        dx, dy = DIRECTIONS[dir]
        nx, ny = obj.x + dx, obj.y + dy
        for other in self.state.at(nx, ny):
            if "PUSH" in self.props(other):
                other.dir = dir
                self._push_and_move(other, dir)
                self.events.append({"event": "pushed", "id": other.id, "dir": dir})
        obj.x, obj.y = nx, ny
        self.events.append({"event": "moved", "id": obj.id, "to": [nx, ny]})

    def _transform(self) -> bool:
        changed = False
        protected = {r.subject for r in self.rules if r.subject == r.complement}
        targets: dict[str, list[str]] = {}
        for r in self.rules:
            if r.is_transform and r.subject != r.complement and r.subject not in protected:
                targets.setdefault(r.subject, []).append(r.complement)
        if not targets:
            return False
        for obj in sorted(self.state.objects.values(), key=lambda o: o.id):
            if obj.noun not in targets:
                continue
            del self.state.objects[obj.id]
            for word in sorted(set(targets[obj.noun])):
                new = self.state.add(word.lower(), obj.x, obj.y, obj.dir)
                self.events.append(
                    {"event": "transformed", "id": obj.id, "into": new.id, "kind": new.kind}
                )
            changed = True
        return changed

    def _destroy(self, obj: Obj, cause: str) -> None:
        if obj.id in self.state.objects:
            del self.state.objects[obj.id]
            self.events.append({"event": "destroyed", "id": obj.id, "cause": cause})

    def _interact(self) -> None:
        cells: dict[tuple[int, int], list[Obj]] = {}
        for obj in self.state.objects.values():
            cells.setdefault((obj.x, obj.y), []).append(obj)
        for (x, y), objs in sorted(cells.items()):
            if len(objs) == 0:
                continue
            props = {o.id: self.props(o) for o in objs}
            doomed: dict[int, str] = {}
            # SINK: a sink and anything else in the cell are destroyed together
            if len(objs) > 1 and any("SINK" in props[o.id] for o in objs):
                for o in objs:
                    doomed.setdefault(o.id, "sink")
            # DEFEAT: YOU objects in a cell with a DEFEAT object
            if any("DEFEAT" in props[o.id] for o in objs):
                for o in objs:
                    if "YOU" in props[o.id]:
                        doomed.setdefault(o.id, "defeat")
            # HOT/MELT: MELT objects in a cell with a HOT object
            if any("HOT" in props[o.id] for o in objs):
                for o in objs:
                    if "MELT" in props[o.id]:
                        doomed.setdefault(o.id, "melt")
            for o in objs:
                if o.id in doomed:
                    self._destroy(o, doomed[o.id])
        # Destruction can break or form no rules (text is never destroyed by
        # these in tier 1 unless it is itself SINK-adjacent), but re-parse so
        # that a sunk text tile takes its rule with it.
        self._update_rules()

    def _update_status(self) -> None:
        you = self.with_prop("YOU")
        if not you:
            self.state.status = NO_YOU
            return
        wins = {(o.x, o.y) for o in self.with_prop("WIN")}
        if any((o.x, o.y) in wins for o in you):
            self.state.status = WON
            self.events.append({"event": "won"})
        else:
            self.state.status = PLAYING

    # -- rendering -----------------------------------------------------

    def render(self, rules: bool = True) -> str:
        """The state as a level file grid (round-trips through parse_level)."""
        s = self.state
        tokens = []
        for y in range(s.height):
            row = []
            for x in range(s.width):
                parts = []
                for o in sorted(s.at(x, y), key=lambda o: o.id):
                    name = o.word if o.is_text else o.kind
                    if not o.is_text and o.dir != "right":
                        name += ":" + SUFFIX_OF[o.dir]
                    parts.append(name)
                row.append("+".join(parts) if parts else ".")
            tokens.append(row)
        width = max(len(t) for row in tokens for t in row)
        lines = [" ".join(t.ljust(width) for t in row).rstrip() for row in tokens]
        if rules:
            lines.append("")
            lines.append(f"# turn {s.turn}  status {s.status}")
            for r in self.rules:
                lines.append(f"# rule: {r}")
        return "\n".join(lines)


def play(level: Level | str | Path, moves: str | list[str]) -> Engine:
    """Run a move sequence. `moves` is a list of actions or a string of
    u/d/l/r/w letters (w = wait), e.g. "rrrrd"."""
    engine = Engine(level)
    if isinstance(moves, str):
        letters = {"u": "up", "d": "down", "l": "left", "r": "right", "w": "wait"}
        moves = [letters[c] for c in moves if not c.isspace()]
    for m in moves:
        engine.step(m)
    return engine
