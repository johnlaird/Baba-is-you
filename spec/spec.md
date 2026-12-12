# BaBa: task specification

**Status: approved by John, 11 December 2026 (D-1 given, D-2 look-ahead, D-3 any win).** Written
from `spec/english-input.txt` (statements S1 to S16) and the stage 1 contract in
`environment/INTERFACE.md`.

## 0. Decisions (John, 11 Dec 2026: all as recommended)

| | decision | recommendation | effect if chosen otherwise |
|---|---|---|---|
| D-1 | **What the agent knows.** Does the agent start with the tier 1 mechanics (S4 to S14) as task knowledge, or must it discover them by acting? | **Given.** The mechanics are the task's rules, written in `design/` like the rules of any other WorldSpec task. Discovering them is a learning-research task in its own right. | Discovery needs an action model learner that is not in the pipeline. Stage 3 would become research rather than compilation. |
| D-2 | **How the agent decides.** Does it plan with look-ahead over its internal model, or act from hand-written heuristics? | **Look-ahead** (the library's selection space, with chunking on, per L5-021), helped by search control (A-9). | Heuristics alone cannot handle rule-making levels (4, 6, 11, 12). |
| D-3 | **What counts as success.** Is any win enough, or must the agent match par? | **Any win within the move cap.** Par is recorded and reported, not required. | Requiring par means `optimize` and a cost metric (options.json, S1), which costs a lot and buys little here (A-10). |

## 1. Routing: branch C (WorldSpec plus situated ^io, with named gaps)

* **Branch B part.** The task plays through the external environment, so `input.soar` copies the
  `^io.input-link` view onto the state (IO-019), and `output.soar` maps task operators onto
  `^command ^action` (L10-018 output form, section 4). Both are ordinary task rules (IO-024).
* **Branch C part.** WorldSpec can express most of the mechanics but not all of them. Each
  missing part is a gap, G-1 to G-4 (section 3). Its rules go in `_escape-<reason>.soar` with the
  attribution headers. Everything WorldSpec does express is written in `design/`.

## 2. Clauses

Every clause names the statements it formalizes.

**World (S1 to S3)**
* C-1. The internal world has one **cell** object per grid square, with `^x ^y`, and the static
  relations `right-of(c1, c2)` and `below(c1, c2)` between neighbours. It is built once, from
  `^game ^width ^height` (A-2).
* C-2. Each environment `^object` becomes a world object of type `thing` or `word`, with
  `kind` (things), `word` (words), `dir` and the relation `at(object, cell)`.
* C-3. Word categories (noun, operator, property) are static task knowledge, written as one
  `category` property per word value.

**Rules (S4 to S7)**
* C-4. `rule(subject-noun, complement)` is a **derived relation**, recomputed in every world
  from word positions: subject word at c1, IS at c2, complement at c3, with c1 to c3 adjacent along
  a row (`right-of`) or a column (`below`). AND chains are expanded to a bounded length (A-4).
* C-5. `has-property(object, P)` is derived from `kind` and `rule(kind, P)`. Every word has PUSH.
* C-6. `transforms(N, M)` holds when `rule(N, M)` holds, M is a noun, and `rule(N, N)` does not
  hold (definition-only negation, W-CHK-009).

**One turn (S8 to S12)**
* C-7. The task operators are `move(direction)` for up, down, left and right, plus `wait`. They
  are always proposed while some object is YOU and the level is not won.
* C-8. `move` steps every YOU object whose path is clear, and pushes the chain in front of it
  (S9). Push chains are bounded to K objects (A-5, G-1).
* C-9. After the player's step, the turn **resolves** in a fixed order: MOVE things step (S10),
  transforms apply (S11), then destruction by SINK, DEFEAT and HOT/MELT (S12). Resolution is
  written as monotonic operators (L15-027) gated by a turn-phase property (A-6, G-2).
* C-10. Objects are never created or deleted in the internal world. A destroyed object gets
  `gone true`, and a transformed thing changes its `kind` in place (A-7, G-3).

**Goal and failure (S13 to S16)**
* C-11. Goal: some YOU object is `at` the same cell as some WIN object.
* C-12. Losing condition, for look-ahead only: no object has YOU (S14). Undo and restart are not
  task operators (A-8).
* C-13. The agent halts on `^gameover true` (IO-022). Winning in its own model does not halt it.

## 3. Open gaps

| id | gap | why WorldSpec cannot say it | target layer | proposed handling |
|---|---|---|---|---|
| G-1 | Push chains of any length (S9) | Derived relations cannot be recursive (`Derived.defn` uses only earlier relations) | agentgen | Enumerate chain lengths 0..K as separate preconditions and effects (A-5). Rules beyond what that expresses go in `_escape-push-chain.soar` |
| G-2 | One turn in several ordered phases (S9 to S12) | An operator's effects are all judged on the state before the action, and there is no phase sequencing other than goal phases (L8-026) | agentgen | A `^turn-phase` property and monotonic resolution operators. Ordering rules not expressible go in `_escape-turn-phases.soar` |
| G-3 | Objects destroyed and created (S7, S12) | Universal conditions expand over the initial world's objects, so objects must not be created or destroyed (WorldSpec README, Limits) | agentgen | `gone` flag and in-place `kind` change (C-10). The input mapping keys world objects by the environment's `^id`. Because a transformed thing gets a new `^id` in the environment, `input.soar` re-identifies it by cell and kind (A-7) |
| G-4 | Every YOU object moves at once (S9) | `each` effects fire per match on the pre-action state, so two YOU objects pushing into one another are judged against stale positions | agentgen | Accept the per-match reading for one YOU object (every level has one). Flag multi-YOU levels as out of scope until lifted (A-3) |
| G-5 | The world differs per level and comes from `^io` (S16) | The compiled initialize operator builds the world file's objects, and repeated-situation control names them (found in stage 3) | agentgen | `_escape-world-from-io.soar`: build cells, items and relations from `^game` and `^observation`, in place of `initialize-baba` |
| G-6 | `resolve` and `settle` are internal to a turn (S9 to S12) | Every task operator becomes an output command on the top state; WorldSpec has no internal-only operator (found in stage 3) | agentgen | `_escape-turn-phases.soar` (stage 4): an output-map entry with no command for each, and `^internal-actions true` on the top state while the turn is in phase shift or settle, so the generated internal apply rules run them there. The model keeps its own turn phases; the world is not re-read from `^io` |
| G-7 | Relations are multi-valued attributes of the world (found in stage 4) | Soar's condition reorderer takes an undeclared attribute to be single-valued; the push effect rules then cross-joined every `^pushcell`, `^open` and `^prop-of` (150 ms a decision) | agentgen | `_firstload.soar`: `multi-attributes` for each relation, before the rules load (3.5 ms a decision) |
| G-8 | Learning (option "learning": default chunk only) (found in stage 4) | With depth counted in operators, chunks chose wrong moves (level 01 lost). With the cost search they choose right on level 01, but building a chunk stalls for minutes on level 03 | competencies | `_escape-learning-off.soar`: `chunk never` until chunk building is fast enough |
| G-9 | Steering the search toward a WIN thing (A-9(b), SC-1) | WorldSpec has no form for the task's estimate of the remaining cost | agentgen | `_escape-search-heuristic.soar`: `^estimated-remaining-cost` = grid distance from a YOU thing to the nearest WIN thing (1 when there is no pair), used by deepening on cost (IDA*) |

## 4. ^io contract

This is the contract in `environment/INTERFACE.md`, section 2, as the task reads it.

* **Input (IO-019, IO-020).** `^game ^width ^height` builds the cells (C-1). Each `^observation
  ^object` (`^id ^kind ^word ^x ^y ^dir`) becomes a world object (C-2). `^object ^property` and
  `^rule` are **not** copied, because the task derives both itself (C-4, C-5). They stay available
  for checking that the model agrees with the environment (scenario T-6).
* **Output (L10-018).** `Output: command command; name attribute action; arguments none; done
  complete failed error; success complete; error failed error; applied complete.` The operator
  handles are the action values: `up down left right wait`.
* **Turn signal (IO-021).** A new command is proposed only after the last one has a `^status` and
  `^observation ^turn` has changed. A blocked move still advances `^turn` (INTERFACE.md, S-6).
* **End (IO-022).** The agent halts on `^gameover true`.

## 5. Assumption ledger

| id | kind | statements | reading chosen |
|---|---|---|---|
| A-1 | intent | S2, S3 | The vocabulary is fixed to tier 1. Tier 2 words (NOT, HAS, MAKE, ...) never appear in this agent's levels |
| A-2 | intent | S1 | The grid size is known from `^game` at the start. Cells are task objects, not environment objects |
| A-3 | intent | S9 | One YOU thing per level at the start. All 13 stage 1 levels meet this. Multi-YOU levels (made by rules such as ROCK IS YOU) are allowed but not guaranteed correct in look-ahead (G-4) |
| A-4 | intent | S4 | AND chains of at most 2 nouns per side are modelled. Every stage 1 level uses at most one AND |
| A-5 | gap | S9 | Push chains of at most K = 2 objects are modelled (3 until stage 4, cut to keep the effect rules cheap). The levels need at most 2. A longer chain in the environment is still played correctly; only look-ahead mispredicts it |
| A-6 | intent | S9 to S12 | The internal turn order is the engine's order, which is the contract's order |
| A-7 | intent | S7, S12 | A transformed thing is the same world object with a new `kind`. `input.soar` matches a new environment `^id` to it by cell and kind |
| A-8 | intent | S14 | Undo and restart are not planned with. The agent may restart if it reaches a state with no YOU (a reactive rule, not look-ahead) |
| A-9 | intent | none | Search control, not from the English (to confirm with John): (a) repeated-situation control over object positions and `gone`, per L14-068; (b) evaluate first the moves that bring a YOU object closer to a WIN object, per L15-026, when the library honours the marks again |
| A-10 | intent | S15 | D-3: any win. Par is reported by the test runner, not optimized |
| A-11 | intent | S2, S3, S6 | (stage 3) Things and word tiles are one type, `item`, with `kind` (`text` for a word tile), `word`, `wclass`, `complement`, `solid`, `dir`, `gone`. Pushed objects keep their facing |
| A-12 | intent | S4, S6 | (stage 3) A static `pattern(noun, and1, is, and2, complement)` relation lists every sentence shape's cells. Phantom cells hold a phantom AND and the sentence TEXT IS PUSH, so word tiles get PUSH by an ordinary rule |
| A-13 | intent | S8 | (stage 3) The wait operator is named `idle` (W-NAM-006 reserves `wait`); the environment takes `idle` as `wait` |

## 6. Derived test scenarios

| id | level(s) | expectation |
|---|---|---|
| T-1 | 01, 02, 03 | win within 3 x par moves, seeds 1 to 3 |
| T-2 | 04, 05 | win by forming or breaking a rule (`^rule` membership changes before the win) |
| T-3 | 06, 11, 12 | win through a noun swap, a transform and AND |
| T-4 | 07, 08, 09, 13 | win without losing every YOU thing (no `no-you` status before the win) |
| T-5 | 10 | win in the presence of a MOVE thing (uses `wait`, or times the crossing) |
| T-6 | all | after every input phase, the agent's derived `rule` and `has-property` equal the environment's `^rule` and `^property` (model agreement check, reported, not a pass condition until G-1 to G-4 are lifted) |
| T-7 | all | every command `^status complete`; the agent halts on `^gameover` |

The move cap is 200 per level, and the decision cap is set by `tests/run_tests.py`.
