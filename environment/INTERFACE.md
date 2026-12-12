# Rule-pushing puzzle engine: interface

**Runnable.** `python scripts/soar_env.py python environment/run.py --level 07-sink`
plays one level with the bare test agent `environment/test-agent/baba-io.soar`.
`python scripts/soar_env.py python tests/test_engine.py` runs the engine, level
and adapter tests.

Written against **pattern version 2.5** of
`.dependencies/soar-env-factory/documents/INTEGRATION-PATTERN.md`.

| file | role |
|---|---|
| `environment/engine.py` | the environment: a pure-Python, deterministic mechanics engine with ASCII level files and rendering |
| `environment/levels/*.txt` | 13 original levels, graded; each records `# teaches:`, `# par:` and `# solution:` |
| `environment/solver.py` | breadth-first solver; a test oracle for level design, never seen by the agent |
| `environment/adapter.py` | `BabaAdapter(EnvironmentAdapter)`: projection and action schema |
| `environment/connector.py` | `BabaConnector(SoarEnvConnector)`: adds keyed `^object` and `^rule` collections (gap G-7, §4) |
| `environment/run.py` | wires adapter and connector to `SoarClient`; one level per run |
| `environment/kernel.py` | picks the kernel: Soar 9.6.6 (default) or Soar-Lite-Rust (`--kernel lite`, or `BABA_KERNEL=lite`) |
| `environment/test-agent/baba-io.soar` | bare I/O test agent: random moves, retracts commands, halts on `^gameover` |

**Kernels.** The same run works on Soar 9.6.6 and on Soar-Lite-Rust. `--kernel lite` binds
pysoarlib's `Python_sml_ClientInterface` import to Soar-Lite's `soarlite.sml` before pysoarlib
loads. Nothing else changes. Soar-Lite's Python package is found at `SOARLITE_PYTHON`, or by
default at `../Soar-Lite-Rust/python`. It needs the pysoarlib calls from Soar-Lite-Rust PR 3 and
a built `_soarlite` module (Windows: `cargo build --release -p soar-py --no-default-features`,
then copy `target/release/_soarlite.dll` to `python/soarlite/_soarlite.pyd`). Measured on
2026-12-11: `tests/run_tests.py` passes on both kernels, and level 1 at srand 5 is won in 59
moves and 118 decisions on each.

Content policy: original object vocabulary (`bot`, `wall`, `rock`, `flag`,
`water`, `lava`, `skull`, `key`, `tile`, `gem`) and original levels only. No
art, music, character names or level designs from the commercial game or its
clones.

---

## 1. The environment survey

The environment is our own code, so every answer cites `environment/engine.py`
in this repository. There is no installed package and no clone to disagree
with it (S-10).

| # | question | answer | source |
|---|---|---|---|
| S-1 | Where does the player-visible state live? | `Engine.state` (`State`: `width`, `height`, `objects: {id: Obj}`, `turn`, `status`), `Engine.rules` (parsed `Rule`s) and `Engine.props(obj)` | `State`, `Obj`, `Rule`, `Engine` |
| S-2 | What is hidden? | Only the level file's `# solution:` and `# par:` header fields. The board is fully observable. The boundary is a **field**: those two never reach the input link | `Level.meta`; `adapter.HIDDEN_FIELDS` |
| S-3 | What does `step` accept? | `up`, `down`, `left`, `right`, `wait`, `undo`, `restart`; anything else raises | `Engine.step`, `ACTIONS` |
| S-4 | Index base? | 0-based `x` (column, left to right) and `y` (row, top to bottom). Actions take no coordinates | `state_from_level` |
| S-5 | What does the counter count? | `turn` counts world turns: +1 per accepted move or `wait`. `undo` restores the earlier turn number; `restart` resets it to 0 | `Engine.step` |
| S-6 | Acceptance test versus the domain's rules | Every move and `wait` is accepted, **including a blocked move** (the world still advances a turn and MOVE objects still move). The engine rejects only `undo` with no history, and any move after the level is won | `Engine.step` |
| S-7 | How is an invalid action reported? | `Engine.last_action_status == "failed"`; state is unchanged. Nothing is fatal | `Engine.step` |
| S-8 | Misleading constructor parameters? | None. The seed is accepted and ignored: a level fixes the whole episode | `BabaAdapter.make` |
| S-9 | Episodic? Reset without reload? | One level is one episode. `Engine.reset(level)` and the `restart` action both reset in place | `Engine.reset` |
| S-10 | Installed versus clone | Not applicable: no external package | |

**Was this survey written before the adapter?** Yes, in substance: the engine
and its tests came first and the adapter only reads them.

**What S-6 means for the agent:** a move into a wall is not an error. Its
command is marked `complete`, `^turn` advances, and the agent must compare
positions to see that nothing moved.

### Mechanics (tier 1), and where they simplify the genre

* Words: nouns `BOT WALL ROCK FLAG WATER LAVA SKULL KEY TILE GEM`; operators
  `IS AND`; properties `YOU WIN STOP PUSH DEFEAT SINK HOT MELT MOVE`.
* A rule is `NOUN (AND NOUN)* IS TERM (AND TERM)*`, read left to right along a
  row or top to bottom down a column. A parse starts at every noun, so
  `A IS B IS C` gives `A IS B` and `B IS C`. Text is always PUSH.
* `X IS Y` (noun) replaces every X with a new Y object, with a **new id**.
  `X IS X` blocks transforms of X.
* Turn order: YOU objects move (in id order, pushing chains); MOVE objects step
  and turn around once if blocked; rules re-parse, transforms apply, rules
  re-parse; then per cell SINK, DEFEAT, HOT/MELT; then the win check.
* Simplifications: the level edge blocks movement (nothing leaves the grid);
  PUSH beats STOP; YOU objects move one at a time in id order rather than
  simultaneously; a cell holding several text tiles reads as its lowest-id
  tile. Tier 2 (NOT, HAS, MAKE, OPEN/SHUT, PULL, WEAK, FLOAT, TEXT and EMPTY
  nouns) is not implemented.
* `^status no-you` (nothing is YOU) is **not** terminal: `undo` and `restart`
  still work, as in the genre.

---

## 2. The contract

### 2.1 Input link

    ^io.input-link
       ^game                                     written once per episode
          ^name        baba
          ^level       LEVEL-NAME                e.g. sink
          ^width       INT
          ^height      INT
       ^observation                              updated in place, each input phase
          ^turn        INT                       world turns, see S-5
          ^status      playing | won | no-you
          ^last-action up | down | left | right | wait | undo | restart | none
          ^last-move-status complete | failed | none
          ^object                                one per object now in the level
             ^id       INT                       stable for the object's life
             ^kind     bot | wall | rock | flag | water | lava | skull | key | tile | gem | text
             ^word     bot | wall | ... | is | and | you | win | ...   text objects only
             ^x        INT                       0-based column
             ^y        INT                       0-based row
             ^dir      up | down | left | right
             ^property you | win | stop | push | defeat | sink | hot | melt | move   zero or more
          ^rule                                  one per active rule
             ^subject  NOUN                      bot | wall | ...
             ^verb     is
             ^complement NOUN-OR-PROPERTY
             ^complement-type noun | property
             ^orientation horizontal | vertical
             ^subject-id INT                     the ^id of each text tile in the rule
             ^verb-id    INT
             ^complement-id INT
       ^gameover       true | false              true on a win or a harness cap

Words are projected **lowercase**, so `^word you` on a text object and
`^property you` on a thing share one vocabulary.

The static parent is `^game`, the factory connector's current constant (pattern
§7 G-2 prefers `environment`; this follows the factory until it changes).

`^object` and `^rule` change membership: a sunk rock's `^object` is removed; a
transform removes the old object and adds a new one with a new `^id`; a rule
appears when its words line up and disappears when they are broken. Every
other attribute is updated in place.

`^property` is the engine's own derived state (`Engine.props`), not a harness
convenience: the engine computes it to run the turn. It is mirrored, per C-12.

### 2.2 Output link and the action schema

    ^io.output-link
       ^command
          ^action      up | down | left | right | wait | idle | undo | restart
          ^status      complete | failed | error   written by the harness

| action | parameters | encodes to |
|---|---|---|
| `up` `down` `left` `right` | none | `Engine.step("<dir>")` |
| `wait` | none | `Engine.step("wait")`: the world turns, YOU does not move |
| `idle` | none | the same as `wait`; for agents whose operator name `wait` is reserved (W-NAM-006). `^last-action` reports `wait` |
| `undo` | none | `Engine.step("undo")`: `failed` when there is no history |
| `restart` | none | `Engine.step("restart")`: undoable |

A move after a win is `failed`. An unknown action or an extra parameter is
`error`, with a named reason, and ends the episode (factory D-08).

### 2.3 Ordering quirks

None beyond pattern Figure 2. The connector is pysoarlib's two-handler shape:
the engine steps inside the output phase, and `^status`, `^observation` and the
collections become visible at the next input phase. A blocked move is
`complete` and advances `^turn` (S-6). Two decisions per move is the floor for
an agent: one to send, one to retract.

---

## 3. Diagrams

Pattern Figure 1 and Figure 2 apply unchanged: one channel, one connector
(`BabaConnector`, a subclass of the factory's `SoarEnvConnector`), one adapter.

---

## 4. Deviations and findings

| | finding | bears on | consequence |
|---|---|---|---|
| F-1 | Objects and rules change membership every few turns. The factory's connector projects only fixed scalars and a fixed grid | gap G-7 | `environment/connector.py` subclasses `SoarEnvConnector` and adds `KeyedCollection` (add on appear, remove on disappear, update in place). It overrides `on_input_phase`, `on_init_soar` and `_terminal_reason` only. Candidate for upstreaming into `harness/wme.py` |
| F-2 | The run is a project-local environment, so it is not in `harness/registry.py` and does not use `./run` | interface-environment skill | `environment/run.py` composes `SoarClient` + `BabaConnector` directly, as the skill prescribes |
| F-3 | `SoarClient.kill()` re-runs `on_init_soar`, which zeroes the connector's counters | none (harness behaviour) | `run.py` reads counters before `kill()` |

No deviation from a pattern default (C-12) is claimed.

---

## 5. Conformance record

Checked against pattern version 2.5 on 2026-12-11.

| criterion | verdict | evidence |
|---|---|---|
| C-01 hidden info | conforms | `tests/test_engine.py` `test_solution_never_projected` |
| C-02 read own structures | conforms | `adapter.py` reads `Engine.state`/`rules`, never `render()` |
| C-03 static vs per-turn | conforms | `^game` vs `^observation` |
| C-04 / C-05 environment owns the end; no halt | conforms | `^gameover`; the test agent halts itself; no `halt` in `environment/*.py` |
| C-06 caps via `^gameover` | conforms | `run.py --max-moves`; measured: 60 moves, `stop_reason: max-moves (60) reached` |
| C-07 action as a value | conforms | §2.2 |
| C-08 named refusal | conforms | factory `validate` |
| C-09 status honesty | conforms | `failed` only for engine rejections (`test_undo_restart_and_failed_undo`) |
| C-10 agent retracts | conforms | `baba-io.soar` `apply*retract-command` |
| C-11 counter not trusted | conforms | `^last-move-status` published |
| C-12 mirror / normalise | conforms | engine vocabulary lowercased only; terminal signal normalised |
| C-13 create once, update in place | conforms | `KeyedCollection`; membership changes only on appear/disappear |
| C-14 exactly the accepted actions | conforms | `ACTIONS` is `engine.ACTIONS` |
| C-15 hierarchy | conforms | `^object` and `^rule` members under `^observation` |
| C-16 next input phase | conforms | no input-link writes from the output handler |
| C-17 one episode per run | conforms | one level per `run.py` call |
| C-18 / C-19 one connector, no copies | conforms | `BabaConnector` subclasses; it copies no factory module |
| C-22 bare test agent | conforms | `environment/test-agent/baba-io.soar` |
| C-23 C-01 test | conforms | as C-01 |
| C-25 reproducible | conforms | level + `--srand`; the engine has no randomness |
| C-26 survey | conforms | §1 |
| C-27 acceptance vs rules | conforms | §1 S-6 |
| C-28 contract matches code | conforms | `test_contract_attributes_match_interface_md` |

## 6. Human play and recordings

`python environment/play.py` plays any level at the keyboard on the same engine the agent uses (arrows or
w a s d to move, space to wait, z to undo, r to restart, q to quit; `--line` for consoles without single-key
input). Each game is recorded to `recordings/<level>--<player>--<time>.jsonl` (format `baba-play/1`, described
in the script's header): the level text, then one line per move with the action, the `^command` action the agent
would send for it (`wait` is `idle`), the thinking time, the engine's events, the rules before and after, and a
full snapshot of the state; the last line gives the result and the solution as u/d/l/r/w letters with undone
moves removed. `python environment/play.py --replay <file>` shows a recording move by move, and `--check`
re-runs it against the engine and reports any difference.
