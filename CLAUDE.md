# CLAUDE.md ? Project Index & Mandatory Workflow

This repository is a standalone Soar agent project initialized from `soar-agent-template`.

**Read On-Disk Skills Before Each Stage:**
Skill guides live in `.claude/skills/<skill-name>/SKILL.md`. Before starting any stage below?and before authoring or editing any `.soar` file?open and read the skill file(s) listed for that stage.

---

## 1. Workspace Initialization & Git Hygiene

1. **Initialize in place first:** Run `python3 scripts/initialize.py` (`python scripts/initialize.py` on Windows) from the repository root as your first command whenever `.dependencies/` is missing:
   ```bash
   python3 scripts/initialize.py
   ```
   Full initialization syncs `.dependencies/`, verifies `SOAR_HOME` (**Soar `9.6.6a2+`**, matching Python SML ABI), builds `.dependencies/soar-code-extension/dist/mcpServer.js` (proxied seamlessly via `scripts/mcp_proxy.js`) and the Lean `4.35.0` binaries (`soar-lean`, `agentgen`, `worldcheck`, `rosiegen`), disarms pushes if `origin` still points at `soar-agent-template`, and installs `.git/hooks/pre-push`.
2. **Dedicated repo & topic branches (`.claude/skills/github-workflow/SKILL.md`):**
   - Every task agent belongs in its own repository (`gh repo create <owner>/<task>-soar --template scijones/soar-agent-template --private --clone`).
   - Work on `<initials>/<topic>` branches and use Draft PRs (`gh pr create --draft`) for cloud checkpoints/CI.
3. **Local cross-repo convention/library experimentation (`.claude/skills/local-conventions/SKILL.md`):**
   - Link local checkouts of `conventions`, `competencies`, or `agentgen` via `python3 scripts/initialize.py --local-dep <repo>=<path>` (or `SOAR_LOCAL_<REPO>` in `.env.local`); local `check.py` passes while stamping `PROVENANCE.md` with `WARNING: LOCAL-DEV-OVERRIDE` (restore pinned releases with `--clear-local-deps` before releasing).
   - Record task-specific conventions and candidate upstream conventions in `conventions/LOCAL-CONVENTIONS.md`.

---

## 2. Project Directory Layout (`VS-PRJ-001`, `IO-024`, `VS-FIL-006`)

```text
<project-repo>/
??? provenance.json               # Pinned .dependencies/ releases + declarative "agent" build block
??? PROVENANCE.md                 # Release, runtime, & local-override summary (written by scripts/build.py)
??? conventions/
?   ??? LOCAL-CONVENTIONS.md      # Project-only conventions + candidate-upstream conventions
??? .dependencies/                # (gitignored) Populated by scripts/initialize.py
??? .mcp.json                     # Connects Claude Code via scripts/mcp_proxy.js -> .dependencies/soar-code-extension/dist/mcpServer.js
??? .claude/                      # Task, Soar, MCP, local-conventions, and github-workflow skills + subagents
??? environment/                  # External environment & SML interface home (INTERFACE.md ^io contract, adapter, runner)
??? spec/                         # english-input.txt, approved spec.md (clauses + A-n assumptions + G-n gaps), options.json
??? design/                       # Formal WorldSpec model (<name>-spec.py / <Task>.lean, *.world, rendered-english.md)
??? agent/
?   ??? load-agent.soar           # Sole top-level .soar file in agent/ (sources competencies + agent/<agent>/<agent>.soar)
?   ??? <agent>/                  # Single VisualSoar v6 project per agent (VS-PRJ-001)
?       ??? <agent>.vsa.json
?       ??? <agent>.soar
?       ??? <agent>/
?           ??? <agent>_source.soar
?           ??? <agent>-rules.soar          # Compiled by scripts/build.py (hash-protected if hand-edited)
?           ??? input.soar / output.soar    # (Optional, IO-024) ^io.input-link / ^io.output-link bridging rules
?           ??? _escape-<reason>.soar       # (Optional, VS-FIL-006) Attributed gap rules (# Shortcoming-Layer / # Entailed-Work)
??? tests/
?   ??? run_tests.py              # Deterministic CLI scenario runner invoked by scripts/check.py
??? scripts/
    ??? initialize.py             # Syncs .dependencies/, arms git guardrails, verifies SOAR_HOME, builds MCP & Lean tools
    ??? build.py                  # Deterministic compiler: design/ -> agent/<agent>/<agent>/<agent>-rules.soar
    ??? check.py                  # Verification gate (schema, worldcheck, shortcoming attribution, MCP, tests, provenance)
    ??? provenance_report.py      # Summarizes repo release tags, commit SHAs, and Soar/Lean/Python versions
    ??? soar_env.py               # Runs any command under unified SOAR_HOME + pysoarlib + soar_sml shim
    ??? wrap_vsa_project.py       # Syncs agent/<agent>/<agent>.vsa.json & <agent>_source.soar
```

---

## 3. Sequential Pipeline (`0 -> 1 -> 2 -> 3 -> 4 -> 5`)

Complete each stage's artifact before advancing to the next stage:

| Order | Stage | Read Before Starting | Required Artifact / Exit Gate |
|---|---|---|---|
| **0** | Workspace Setup | `.claude/skills/initialize-workspace/SKILL.md` | `python3 scripts/initialize.py` |
| **1** | External Env & `^io` | `.claude/skills/interface-environment/SKILL.md` | `environment/INTERFACE.md` authored first |
| **2** | Task Spec & Options | `.claude/skills/specify/SKILL.md` + `conventions/LOCAL-CONVENTIONS.md` | `spec/spec.md` + `spec/options.json` |
| **3** | Formal `WorldSpec` Build | `.claude/skills/design-lean/SKILL.md` | `design/*` -> `python3 scripts/build.py` |
| **4** | `^io` or Gap `.soar` Rules & Datamap | `.claude/skills/soar-style-conventions/SKILL.md` **+** `.claude/skills/create-{elaboration,operator,preference}-productions/SKILL.md` **+** `.claude/skills/use-soar-mcp/SKILL.md` | `input.soar`/`output.soar` or attributed `_escape-*.soar`; `.vsa.json` validated via `soar` MCP |
| **5** | Batch Tests & Triage | `.claude/skills/debug-triage/SKILL.md` | `python3 scripts/check.py` exits `0` |

---

## 4. Upstream Causality & Metaconvention Discipline

1. **Compile task rules from `design/` (`WorldSpec` -> `python3 scripts/build.py`):**
   - Keep `^io.input-link` / `^io.output-link` bridging rules in `input.soar` / `output.soar` (`IO-024`).
   - Whenever a downstream fix modifies `<agent>-rules.soar` directly or adds rules in `_escape-<reason>.soar` (or another `.soar` file), it reflects an upstream shortcoming that must be attributed at the top of that `.soar` file:
     ```soar
     # Shortcoming-Layer: conventions | competencies | agentgen | local-conventions
     # Entailed-Work: <what upstream convention, library rule, or compiler change retires this>
     ```
   - `scripts/build.py` protects hand-edited `<agent>-rules.soar` via `design/.generated-rules.sha256`, and `scripts/check.py` requires those two attribution headers (`exit 1` if missing; prints `[ENTAILED UPSTREAM WORK]` during local dev; `python3 scripts/check.py --strict-codegen` verifies zero remaining drift once lifted).
2. **Always finish with `python3 scripts/check.py` exiting `0` and `PROVENANCE.md` up to date.**
