"""Engine, level and adapter tests. Standard library only.

    python tests/test_engine.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environment.engine import (  # noqa: E402
    NO_YOU,
    PLAYING,
    WON,
    Engine,
    parse_level,
    play,
    state_from_level,
)

LEVEL_DIR = ROOT / "environment" / "levels"
LEVEL_FILES = sorted(LEVEL_DIR.glob("*.txt"))


def lvl(text: str):
    return parse_level(text)


def kinds_at(engine: Engine, x: int, y: int) -> list[str]:
    return sorted(o.word or o.kind for o in engine.state.at(x, y))


class TestLevels(unittest.TestCase):
    def test_there_is_a_graded_set(self):
        self.assertGreaterEqual(len(LEVEL_FILES), 10)

    def test_every_level_has_metadata(self):
        for path in LEVEL_FILES:
            level = parse_level(path.read_text(), path.stem)
            for key in ("name", "teaches", "par", "solution"):
                self.assertIn(key, level.meta, f"{path.name} lacks # {key}:")
            self.assertEqual(int(level.meta["par"]), len(level.meta["solution"]), path.name)

    def test_every_recorded_solution_wins_exactly_at_its_end(self):
        letters = {"u": "up", "d": "down", "l": "left", "r": "right", "w": "wait"}
        for path in LEVEL_FILES:
            level = parse_level(path.read_text(), path.stem)
            engine = Engine(level)
            self.assertEqual(engine.state.status, PLAYING, f"{path.name} starts won or dead")
            moves = level.meta["solution"]
            for i, c in enumerate(moves):
                self.assertNotEqual(engine.state.status, WON, f"{path.name} won early at {i}")
                engine.step(letters[c])
            self.assertEqual(engine.state.status, WON, f"{path.name}: solution does not win")

    def test_render_round_trips(self):
        for path in LEVEL_FILES:
            level = parse_level(path.read_text(), path.stem)
            engine = Engine(level)
            again = Engine(parse_level(engine.render(rules=False)))
            self.assertEqual(engine.render(), again.render(), path.name)


class TestMechanics(unittest.TestCase):
    def test_you_moves_and_wins_on_flag(self):
        e = play(lvl("BOT IS YOU . .\nFLAG IS WIN . .\nbot . . . flag"), "rrr")
        self.assertEqual(e.state.status, PLAYING)
        e.step("right")
        self.assertEqual(e.state.status, WON)

    def test_edge_blocks(self):
        e = play(lvl("BOT IS YOU\n. . bot"), "rr")
        self.assertEqual(kinds_at(e, 2, 1), ["bot"])
        self.assertEqual(e.state.turn, 2)  # a blocked move still takes a turn

    def test_stop_blocks(self):
        e = play(lvl("BOT IS YOU . .\nWALL IS STOP . .\nbot wall . . ."), "r")
        self.assertEqual(kinds_at(e, 0, 2), ["bot"])

    def test_push_chain_and_blocked_chain(self):
        e = play(lvl("BOT IS YOU . .\nROCK IS PUSH . .\nbot rock rock . ."), "r")
        self.assertEqual(kinds_at(e, 1, 2), ["bot"])
        self.assertEqual(kinds_at(e, 3, 2), ["rock"])
        e = play(lvl("BOT IS YOU .\nROCK IS PUSH .\nbot rock rock rock"), "r")
        self.assertEqual(kinds_at(e, 0, 2), ["bot"])  # chain against the edge

    def test_push_beats_stop(self):
        e = play(lvl("BOT IS YOU . .\nROCK IS PUSH . .\nROCK IS STOP . .\nbot rock . . ."), "r")
        self.assertEqual(kinds_at(e, 2, 3), ["rock"])

    def test_text_is_always_push_and_rules_form_and_break(self):
        e = Engine(lvl("BOT IS YOU . .\n. . . . .\nFLAG IS . WIN .\n. . . . bot"))
        self.assertNotIn("FLAG IS WIN", [str(r) for r in e.rules])
        e.step("up")  # bot (4,3) -> (4,2)
        e.step("left")  # pushes WIN from (3,2) to (2,2)
        self.assertIn("FLAG IS WIN", [str(r) for r in e.rules])
        e.step("down")
        e.step("left")
        e.step("up")  # push WIN up out of the sentence
        self.assertNotIn("FLAG IS WIN", [str(r) for r in e.rules])

    def test_vertical_rules_and_and(self):
        e = Engine(lvl("BOT ROCK\nAND .\nFLAG .\nIS .\nWIN ."))
        self.assertEqual(sorted(str(r) for r in e.rules), ["BOT IS WIN", "FLAG IS WIN"])
        e = Engine(lvl("BOT IS YOU AND WIN"))
        self.assertEqual(sorted(str(r) for r in e.rules), ["BOT IS WIN", "BOT IS YOU"])

    def test_no_backwards_or_partial_rules(self):
        e = Engine(lvl("YOU IS BOT\nBOT IS .\nIS YOU ."))
        self.assertEqual(e.rules, [])

    def test_transform_and_self_protection(self):
        e = play(lvl("BOT IS YOU . .\nROCK IS . FLAG .\n. . . . bot\nrock . . . ."), "ul")
        # bot (4,2) -> (4,1), then pushes FLAG from (3,1) to (2,1)
        self.assertIn("ROCK IS FLAG", [str(r) for r in e.rules])
        self.assertEqual(kinds_at(e, 0, 3), ["flag"])
        e = Engine(lvl("BOT IS YOU . .\nROCK IS FLAG . .\nROCK IS ROCK . .\nrock . . . bot"))
        e.step("wait")
        self.assertEqual(kinds_at(e, 0, 3), ["rock"])

    def test_sink_destroys_both(self):
        e = play(lvl("BOT IS YOU . .\nROCK IS PUSH . .\nWATER IS SINK . .\nbot rock water . ."), "r")
        self.assertEqual(kinds_at(e, 2, 3), [])
        self.assertEqual(kinds_at(e, 1, 3), ["bot"])

    def test_defeat_destroys_you(self):
        e = play(lvl("BOT IS YOU . .\nSKULL IS DEFEAT . .\nbot skull . . ."), "r")
        self.assertEqual(kinds_at(e, 1, 2), ["skull"])
        self.assertEqual(e.state.status, NO_YOU)

    def test_hot_melts_melt_only(self):
        e = play(lvl("BOT IS YOU .\nLAVA IS HOT .\nBOT IS MELT .\nbot lava . ."), "r")
        self.assertEqual(e.state.status, NO_YOU)
        e = play(lvl("BOT IS YOU .\nLAVA IS HOT .\n. . . .\nbot lava . ."), "r")
        self.assertEqual(kinds_at(e, 1, 3), ["bot", "lava"])

    def test_move_bounces(self):
        e = Engine(lvl("SKULL IS MOVE\nBOT IS YOU\nskull:r . bot"))
        e.step("wait")
        self.assertEqual(kinds_at(e, 1, 2), ["skull"])
        e.step("wait")
        self.assertEqual(kinds_at(e, 2, 2), ["bot", "skull"])  # skull is not STOP
        e.step("wait")  # edge: turns around and steps left
        self.assertEqual(kinds_at(e, 1, 2), ["skull"])

    def test_undo_restart_and_failed_undo(self):
        e = Engine(lvl("BOT IS YOU .\n. bot . ."))
        e.step("undo")
        self.assertEqual(e.last_action_status, "failed")
        e.step("right")
        e.step("right")
        e.step("undo")
        self.assertEqual(kinds_at(e, 2, 1), ["bot"])
        self.assertEqual(e.state.turn, 1)
        e.step("restart")
        self.assertEqual(kinds_at(e, 1, 1), ["bot"])
        e.step("undo")  # restart is undoable
        self.assertEqual(kinds_at(e, 2, 1), ["bot"])

    def test_copy_is_independent(self):
        e = Engine(lvl("BOT IS YOU .\n. bot . ."))
        c = e.copy()
        c.step("right")
        self.assertEqual(kinds_at(e, 1, 1), ["bot"])
        self.assertEqual(kinds_at(c, 2, 1), ["bot"])

    def test_no_moves_after_win(self):
        e = play(lvl("BOT IS YOU\nFLAG IS WIN\nbot flag ."), "r")
        self.assertEqual(e.state.status, WON)
        e.step("right")
        self.assertEqual(e.last_action_status, "failed")


class TestAdapter(unittest.TestCase):
    """C-01 and C-28 checks that need no Soar kernel."""

    def setUp(self):
        try:
            from environment.adapter import HIDDEN_FIELDS, LEVELS, BabaAdapter
        except ImportError as exc:  # harness not on the path
            self.skipTest(f"soar-env-factory harness not importable: {exc}")
        self.BabaAdapter, self.LEVELS, self.HIDDEN = BabaAdapter, LEVELS, HIDDEN_FIELDS

    def _projected(self, adapter) -> str:
        return repr((adapter.static_facts(), adapter.observation(),
                     adapter.objects(), adapter.rules()))

    def test_solution_never_projected(self):
        for name in self.LEVELS:
            a = self.BabaAdapter(variant=name)
            a.reset(seed=None)
            text = self._projected(a)
            for field in self.HIDDEN:
                self.assertNotIn(field, text)
            self.assertNotIn(repr(a.env.level.meta["solution"]), text)

    def test_contract_attributes_match_interface_md(self):
        """C-28: every attribute the adapter projects is named in INTERFACE.md."""
        doc = (ROOT / "environment" / "INTERFACE.md").read_text(encoding="utf-8")
        a = self.BabaAdapter(variant=self.LEVELS[-1])
        a.reset(seed=None)
        names = set(a.static_facts()) | set(a.observation())
        for facts in a.objects().values():
            names |= set(facts)
        for facts in a.rules().values():
            names |= set(facts)
        names |= {"id", "object", "rule", "game", "observation", "gameover", "command",
                  "action", "status"}
        for n in sorted(names):
            self.assertIn(f"^{n}", doc, f"^{n} is projected but not in INTERFACE.md")

    def test_every_action_accepted(self):
        a = self.BabaAdapter(variant=self.LEVELS[0])
        a.reset(seed=None)
        for action in ("up", "down", "left", "right", "wait", "undo", "restart"):
            params = a.validate(action, {"action": action})
            a.env.step(a.encode_action(action, params))
            self.assertFalse(a.last_move_invalid(), action)


if __name__ == "__main__":
    unittest.main(verbosity=1)
