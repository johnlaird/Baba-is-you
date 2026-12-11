---
name: design-lean
description: Author design/ (WorldSpec), configure provenance.json's "agent" block, compile deterministically via scripts/build.py into agent/<agent>/ (VS-PRJ-001), and pass scripts/check.py --skip-tests.
---

# Formal Design & Deterministic Build (`/design-lean`)

1. Read approved `spec/spec.md`, `conventions/LOCAL-CONVENTIONS.md`, `.dependencies/conventions/World-Conventions-Spec-v8.md`, `.dependencies/agentgen/agentgen/WorldSpec/Types.lean`, and `.dependencies/agentgen/examples/`.
2. **Author `design/` and compile via `scripts/build.py`:**
   - Author `design/init.world` (plus any `final.world` / `fail.world`) and `design/<agent>-spec.py` (or Lean `WorldSpec`).
   - Configure the `"agent"` build block in `provenance.json`:
     ```json
     "agent": {
       "name": "<agent>",
       "mode": "worldspec-py",
       "spec_py": "design/<agent>-spec.py",
       "world_file": "design/init.world"
     }
     ```
   - Run the deterministic compiler:
     ```bash
     python3 scripts/build.py
     ```
     *(When running `worldspec_py.py` directly for `check` / `explore` / `replay`, run via `python3 scripts/soar_env.py ...` or set `PYTHONPATH=.dependencies/agentgen/worldgen`.)*
   - For Branch B (`IO-024`), place `^io`-bridging rules in `agent/<agent>/<agent>/input.soar` (and/or `output.soar`), then re-run `python3 scripts/build.py` to register them in `<agent>_source.soar` & `<agent>.vsa.json`.
3. **For `G-n` convention/tooling gaps (`VS-FIL-006`):**
   - Keep the `WorldSpec` model in `design/`, place only the gap-specific rules in `agent/<agent>/<agent>/_escape-<reason>.soar` with mandatory upstream attribution headers at the top of the file:
     ```soar
     # Gap: G-1
     # Shortcoming-Layer: conventions | competencies | agentgen | local-conventions
     # Entailed-Work: <what upstream convention, library rule, or compiler change retires this>
     ```
   - Re-run `python3 scripts/build.py` to sync `<agent>_source.soar` and `<agent>.vsa.json`.
4. **Update `.vsa.json` datamap via `soar` MCP & run the static gate:**
   - Use `use-soar-mcp` tools (`datamap_*`) to declare task/I/O attributes in `agent/<agent>/<agent>.vsa.json`.
   - **Exit gate:** Run `python3 scripts/check.py --skip-tests` and resolve any errors until it exits `0`.
