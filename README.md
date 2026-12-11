# Soar Agent Project Template (`soar-agent-template`)

Starter repository for building, testing, and debugging a Soar agent in an environment with pinned versions of `conventions`, `competencies`, `agentgen`, `soar-env-factory`, `pysoarlib`, and `soar-code-extension`.

## Prerequisites
- **`SOAR_HOME`** pointing to **Soar `9.6.6a2`** (`Soar 9.6.6a2-draft-20261210` / `fix/lean4-kernel-defects` `bin/` or `out/` directory — stock `9.6.6` is **not** supported because `soar-library v2.51` requires the `$` constant-match and EBC fixes).
- **Python 3.12+** matching the Python minor version your `SOAR_HOME` SML bindings were compiled against (`initialize.py` checks this automatically), **Git** + **GitHub CLI (`gh auth login`)**, **Lean 4 (`elan`)**, and **Node.js 22+** (for the Soar MCP server).

## Quick Start

1. Create a dedicated repository for your task agent from this template (never push task work back to `soar-agent-template`):
   ```bash
   gh repo create <owner>/<task>-soar --template scijones/soar-agent-template --private --clone
   cd <task>-soar
   ```
   *(Or unzip an offline bundle copy onto disk.)*
2. Initialize the workspace from the terminal before launching Claude (note: `.mcp.json` also routes through `scripts/mcp_proxy.js` so launching `claude` first and saying *"Initialize this workspace"* works in the same session too):
   ```bash
   python3 scripts/initialize.py
   claude
   ```

## Canonical Commands (Shared by Local Workflow, Skills, & CI)

- `python3 scripts/initialize.py` — Materializes `.dependencies/`, arms git push guardrails, verifies `SOAR_HOME`, and prepares MCP + Lean tools (pass `--local-dep <repo>=<path>` for local cross-repo convention/library iteration; `--clear-local-deps` to restore pinned releases).
- `python3 scripts/build.py` — Deterministically compiles `design/` via `agentgen` into `agent/<agent>/` (`VS-PRJ-001`), writes `PROVENANCE.md`, and updates `design/rendered-english.md`.
- `python3 scripts/provenance_report.py` — Prints (or `--write`s to `PROVENANCE.md`, or `--json`) a one-glance summary of all pinned repository releases, checked-out `.dependencies/` commits (or active `LOCAL-DEV-OVERRIDE`s), and Soar/Lean/Python/Node versions used to produce the agent.
- `python3 scripts/check.py` — Runs the unified verification gate (reproducibility, `worldcheck`, `# Shortcoming-Layer:` / `# Entailed-Work:` attribution audit, `IO-024` / `VS-FIL-006` file-role audit, VisualSoar + MCP datamap validation, `SOAR_HOME` load check, `tests/run_tests.py`, and `.dependencies/` provenance check; pass `--release` or `--strict-codegen` for release/CI enforcement).

## Project Layout

- `conventions/LOCAL-CONVENTIONS.md` — Project-only conventions and incubating `candidate-upstream` conventions
- `environment/` — Environment & SML interface (`INTERFACE.md` `^io` contract, local `EnvironmentAdapter`, simulator config)
- `spec/` — `english-input.txt`, human-approved `spec.md` (clauses, assumption ledger, open gaps), `options.json`
- `design/` — Formal `WorldSpec` / Lean task model (`*-spec.py` or `*.lean`), `.world` files, `rendered-english.md`
- `agent/` — `load-agent.soar` + the agent's single VisualSoar project `agent/<agent>/` (`<agent>.vsa.json`, `<agent>.soar`, `<agent>/<agent>-rules.soar`, optional `input.soar`/`output.soar` per `IO-024`, optional `_escape-<reason>.soar` per `VS-FIL-006`)
- `tests/` — `run_tests.py` + scenario definitions & Lean/Python replay checks
