# design/: the BaBa WorldSpec model

| file | what it is |
|---|---|
| `baba-spec.py` | the task description (WorldSpec in Python): derived relations, operators, goal, losing condition, assumptions |
| `make_world.py` | writes the world file of any level from `environment/levels/` (cells, items, directions, turn, `at`, `next`, `pattern`) |
| `init.world` | level 01, the world `scripts/build.py` compiles with (`python design/make_world.py environment/levels/01-first-steps.txt design/init.world`) |
| `check_model.py` | plays every level's recorded solution (and, with `--random N`, N random 30-move games) in the engine and in the model, and compares the live objects, the rules and the status after every turn |
| `baba.lean`, `rendered-english.md`, `.generated-rules.sha256` | written by `scripts/build.py` |

## How the model reads the game

* **Objects.** `cell` (one per square, plus four phantom `void-*` cells), `item` (things and word tiles alike,
  A-11), `direction` (up, down, left, right, with `heading` and `opposite`), and one `turn` object whose
  `phase` is `player`, `shift` or `settle`.
* **Rules (C-4, A-12).** The static relation `pattern(noun, and1, is, and2, complement)` lists the cells of every
  sentence shape along a row or a column; the derived relation `rule(noun-word, complement-word)` holds when live
  words of the right classes sit in those cells. The phantom cells hold an AND (for the slots of a sentence
  without one) and the sentence TEXT IS PUSH, which gives every word tile PUSH (S6) by the same rule as any other.
* **Properties (C-5).** `prop-of(item, word)`; then `stopper-at`, `pushcell`, `open`, `transforms`,
  `mover-blocked` and `lost`, each defined from the ones before (no recursion).
* **A turn (C-9, A-6)** is three operators: `up`/`down`/`left`/`right`/`idle` (the player), then `resolve`
  (MOVE things step or bounce, and transformations), then `settle` (SINK, DEFEAT, HOT/MELT set `gone yes`).
  `resolve` and `settle` are monotonic (L15-027). Push chains of 0 to 3 cells are separate `each` effects (A-5).
* **Goal**: in phase `player`, a YOU item and a WIN item share a cell. **Losing**: in phase `player`, nothing is YOU.

## Checks (11 Dec 2026)

* `python design/check_model.py`: all 13 recorded solutions agree with the engine turn by turn, and the model's
  goal holds at the end of each.
* `python design/check_model.py --random 4`: 52 random 30-move games (4 per level), no disagreement.
* `python scripts/build.py` compiles 133 rules; `python scripts/check.py --skip-tests` passes, with the datamap
  (1239 undeclared references) tracked for stage 4.

## Stage 4 (spec G-5 to G-8)

- `agent/baba/baba/input.soar` copies `^io.input-link` onto `^percept`.
- `_escape-world-from-io.soar` builds the world (cells, items, `at`, `next`, `pattern`) from `^percept` on every
  level, in place of `initialize-baba` (G-5); `_escape-repeated-situation.soar` is the repeated-situation control
  over any level's objects (A-9a).
- `_escape-turn-phases.soar` runs `resolve` and `settle` internally on the top state (G-6); `output.soar` halts on
  the gameover signal.
- `_firstload.soar` declares how many values each relation has, so Soar orders the rule conditions well (G-7).
- `_escape-learning-off.soar` turns chunking off (G-8).
- Search: a move costs 1 and `resolve`/`settle` cost 0, with iterative deepening on cost (`cost-metric unit`,
  `iterative-step cost`, `cost-quantum 1`), so a turn is one search step; `_escape-search-heuristic.soar` adds the
  distance from a YOU thing to the nearest WIN thing as the estimate of the remaining cost (G-9), which makes the
  search IDA*.
- `scripts/datamap_task.py` declares the task's working memory in `baba.vsa.json` through the Soar MCP server.
