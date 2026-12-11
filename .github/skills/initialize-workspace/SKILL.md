---
name: initialize-workspace
description: Initialize this Soar agent project workspace by syncing pinned .dependencies/ (or --local-dep overrides), arming git push guardrails, verifying SOAR_HOME, and building the Soar MCP server and Lean 4 tools.
---

# Initialize Workspace

Run `python3 scripts/initialize.py` directly in this repository root as your first command:
```bash
python3 scripts/initialize.py
```
*(On Windows, `python scripts/initialize.py` also works. If sibling `../remotes/*.git` and `../offline-cache/` exist from an offline bundle, `initialize.py` uses them automatically with zero network access.)*

1. **Run full initialization in place:**
   - `initialize.py` locates `SOAR_HOME` / `SOAR_BIN` / `PATH` directly, builds `.dependencies/soar-code-extension/dist/mcpServer.js` and the Lean `4.35.0` tools (`soar-lean`, `agentgen`, `worldcheck`, `rosiegen`), disarms pushes if `origin` still points at `soar-agent-template`, and installs `.git/hooks/pre-push`.
   - For cross-repo local experimentation against uncommitted sibling checkouts, pass `--local-dep <repo>=<path>` (e.g., `--local-dep conventions=../conventions`); clear later with `--clear-local-deps`.
2. **Check `.dependencies/INITIALIZED.json` & console summary:**
   - If `SOAR_HOME` was not found (or points to stock `9.6.6` instead of `9.6.6a2+`), ask the user for their local **Soar `9.6.6a2+`** (`fix/lean4-kernel-defects` draft build) `bin/` or `out/` path, write `SOAR_HOME=<path>` to `.env.local`, and re-run `python3 scripts/initialize.py`.
   - If Lean 4 (`lake` / `elan`) is missing in a Linux sandbox, run `bash .dependencies/agentgen/install-lean-sandbox.sh` and re-run `python3 scripts/initialize.py`.
   - If private GitHub cloning requires authentication, ask the user to run `gh auth login` and re-run `python3 scripts/initialize.py`.
3. Read `.dependencies/conventions/CLAUDE.md` and `conventions/LOCAL-CONVENTIONS.md` before starting specification or design work.
