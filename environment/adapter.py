"""`BabaAdapter`: the rule-pushing puzzle engine as a soar-env-factory adapter.

The contract this implements is `environment/INTERFACE.md`. The adapter is a
projection only: it reads the engine's own state (C-02) and never projects a
level's recorded solution or par (C-01). Everything else in the engine is
player-visible, because the game is fully observable.

Scalars go through the factory's general `ScalarGroup` path (`static_facts`,
`observation`). The object and rule collections change membership during an
episode, which the factory's connector cannot yet express (pattern gap G-7),
so `environment/connector.py` maintains them from `objects()` and `rules()`.
"""

from __future__ import annotations

from pathlib import Path

from harness.adapter import EnvironmentAdapter, HarnessError

from environment.engine import ACTIONS, PROPERTIES, Engine, load_level

LEVEL_DIR = Path(__file__).resolve().parent / "levels"
LEVELS = tuple(sorted(p.stem for p in LEVEL_DIR.glob("*.txt")))

#: Level-file header fields that must never reach the input link (C-01).
HIDDEN_FIELDS = ("solution", "par")


class BabaAdapter(EnvironmentAdapter):
    name = "baba"
    variants = LEVELS
    default_variant = LEVELS[0] if LEVELS else ""
    output_command = "command"

    #: Every action takes no parameters (C-07, C-14). `idle` is a synonym of `wait`, for agents in
    #: which `wait` is a reserved operator name (World-Conventions W-NAM-006).
    ACTIONS = {action: {} for action in ACTIONS + ("idle",)}

    # -- lifecycle ---------------------------------------------------------

    def make(self, seed: int | None) -> Engine:
        # The engine is deterministic and a level fixes the whole episode, so
        # the seed changes nothing. It is accepted so the runner's logging of
        # seeds (C-25) stays uniform.
        self.seed = seed
        level = load_level(LEVEL_DIR / f"{self.variant}.txt")
        return Engine(level)

    def static_facts(self) -> dict:
        lvl = self.env.level
        return {
            "name": self.name,
            "level": lvl.name,
            "width": lvl.width,
            "height": lvl.height,
        }

    def observation(self) -> dict:
        return {
            "turn": self.env.state.turn,
            "status": self.env.state.status,
            "last-action": self.env.last_action or "none",
            "last-move-status": self.env.last_action_status,
        }

    # -- collections (maintained by environment/connector.py) --------------

    def objects(self) -> dict[int, dict]:
        """`{id: facts}` for every object now in the level."""
        out = {}
        for obj in self.env.state.objects.values():
            facts = {
                "kind": obj.kind,
                "x": obj.x,
                "y": obj.y,
                "dir": obj.dir,
                "property": sorted(p.lower() for p in self.env.props(obj)),
            }
            if obj.is_text:
                facts["word"] = obj.word.lower()
            out[obj.id] = facts
        return out

    def rules(self) -> dict[tuple, dict]:
        """`{(subject-id, verb-id, complement-id): facts}` for every active rule."""
        out = {}
        for r in self.env.rules:
            out[(r.subject_id, r.verb_id, r.complement_id)] = {
                "subject": r.subject.lower(),
                "verb": "is",
                "complement": r.complement.lower(),
                "complement-type": "property" if r.complement in PROPERTIES else "noun",
                "orientation": r.orientation,
                "subject-id": r.subject_id,
                "verb-id": r.verb_id,
                "complement-id": r.complement_id,
            }
        return out

    # -- outcome -----------------------------------------------------------

    def is_terminal(self) -> bool:
        return self.env.done

    def last_move_invalid(self) -> bool:
        return self.env.last_action_status == "failed"

    def encode_action(self, action: str, params: dict) -> str:
        if action == "idle":
            return "wait"
        if action not in ACTIONS:
            raise HarnessError(f"unknown action {action!r}")
        return action

    def outcome(self) -> dict:
        return {
            "level": self.env.level.name,
            "status": self.env.state.status,
            "done": self.env.done,
            "turn": self.env.state.turn,
        }
