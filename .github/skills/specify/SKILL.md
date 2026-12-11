---
name: specify
description: Turn spec/english-input.txt and any environment/^io contract into spec/spec.md and spec/options.json using a 3-branch WorldSpec routing decision tree.
---

# Specify Task & Route Cleanly (`/specify`)

1. Ensure `.dependencies/` is initialized (`python3 scripts/initialize.py`).
2. Read before drafting:
   - `.dependencies/conventions/CLAUDE.md`, `ENGLISH-TASK-GUIDE.md`, `World-Conventions-Spec-v8.md`, and `IO-Conventions-Proposed.md` (`IO-019..024`)
   - `conventions/LOCAL-CONVENTIONS.md` (and record any new domain-specific conventions there via `local-conventions`)
   - `.dependencies/competencies/docs/Search-Settings-Intake-Checklist-v1.md` & `Option-Selection-Guide-v1.md`
   - `environment/INTERFACE.md` (when an external environment is used; see `interface-environment`).
3. Classify the task into **one of three branches** in `spec/spec.md`:
   - **Branch A ? Pure `WorldSpec` (`internal` `^environment none`, `stub` `^perform-action`, or `L10-018` `Output:` map up to 7 arguments):**
     100% of task rules compile from `design/` via `python3 scripts/build.py`.
   - **Branch B ? `WorldSpec` Task + Situated `^io` Mapping (`IO-019` / `IO-024`):**
     Core task logic compiles from `design/` into `<agent>-rules.soar` via `scripts/build.py`; `input.soar` / `output.soar` inside `agent/<agent>/<agent>/` hold `^io.input-link` -> state and state -> `^io.output-link` bridging rules.
   - **Branch C ? Task Hits a Concrete `WorldSpec` / Convention Gap (`G-n`, `VS-FIL-006`):**
     Model everything `WorldSpec` expresses in `design/`, record `G-n` + target upstream layer in `spec/spec.md`'s **Open Gaps** table, and isolate only the gap rules in `_escape-<reason>.soar` carrying `# Shortcoming-Layer:` and `# Entailed-Work:` headers (or pause for user guidance in interactive mode if the whole task is outside `WorldSpec`).
4. Draft `spec/spec.md` (Numbered Clauses, Assumption Ledger `A-1..A-k` for English ambiguities, Open Gaps `G-1..G-m`, `^io` Contract, Derived Test Scenarios) and `spec/options.json`.
5. **Gate:** In interactive mode, pause and confirm `spec/spec.md` with the user (especially when any `G-n` gap applies) before `/design-lean`.
