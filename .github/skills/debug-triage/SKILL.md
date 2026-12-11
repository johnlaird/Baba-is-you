---
name: debug-triage
description: Author deterministic tests/run_tests.py, run scripts/check.py, and diagnose failing seeds via live Soar MCP (port 12121) and trace/inefficiency analyzers under "Propose, don't auto-fix" (supporting both lifting into design/ and tracked hand-edit fixes).
---

# Deterministic Testing & Live Kernel Triage (`/debug-triage`)

1. **Author `tests/run_tests.py` & run `python3 scripts/check.py`:**
   - `scripts/check.py` validates VisualSoar `.vsa.json` + `soar` MCP datamaps, checks `SOAR_HOME` loading, runs `tests/run_tests.py` via `soar_env.py`, and inventories any hand-edit / codegen drift against `design/`.
2. **If a test fails or runs slowly — Diagnose with Evidence:**
   - Offline trace/profiling: use `analyze-soar-run-logs` and `identify-soar-inefficiency`.
   - Live kernel inspection: launch the failing seed with port `12121` open and attach via `soar` MCP (`agent_runtime_connect`; see `use-soar-mcp` or `soar-mcp-debugger`).
   - In interactive mode, propose the diagnosis before editing; in autonomous mode (or when asked to fix), apply the verified repair directly:
     - **Lift into `design/`** when `WorldSpec` expresses the fix cleanly (then run `python3 scripts/build.py`), OR
     - **Apply a targeted one-off fix directly to existing `.soar` rules** (e.g. `<agent>-rules.soar` or operator/elaboration files). `scripts/build.py` protects that edit from accidental overwrite, and `scripts/check.py` exits `0` while tracking the diff in its inventory until lifted into `design/` or filed as an upstream Issue.
