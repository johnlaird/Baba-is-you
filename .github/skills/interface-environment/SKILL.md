---
name: interface-environment
description: Design, implement, or run an external Soar environment interface using .dependencies/soar-env-factory/ (INTEGRATION-PATTERN.md, PLACEMENT.md, EnvironmentAdapter, and SoarEnvConnector). Use whenever connecting an agent to a simulator or external ^io environment.
---

# External Environment Interfacing (`soar-env-factory`)

Before writing any adapter, harness code, or situated `^io` rules, read:
1. `.dependencies/soar-env-factory/CLAUDE.md`
2. `.dependencies/soar-env-factory/documents/INTEGRATION-PATTERN.md` (Survey -> `INTERFACE.md` contract -> `EnvironmentAdapter` on `SoarEnvConnector`)
3. `.dependencies/soar-env-factory/documents/PLACEMENT.md`
4. `.dependencies/soar-env-factory/documents/templates/INTERFACE-TEMPLATE.md` (copy into `environment/INTERFACE.md` for your contract—**ignore its §0 Step 3–4 about creating symlinks or editing `harness/registry.py`**, which applies only when upstreaming directly inside the `soar-env-factory` repo; never edit `.dependencies/`!)
5. `.dependencies/conventions/IO-Conventions-Proposed.md` (and `World-Conventions-Spec-v8.md` `L10-018`)

## Non-Negotiable Environment Rules

1. **Soar controls its own execution — NEVER halt Soar from Python:**
   - Never call `execute_command("halt")`, `"stop"`, or `"interrupt"` from the harness/adapter.
   - Signal episode end via `^gameover true | false` on `^io.input-link` (including move/decision caps). Ongoing multi-episode agents set `(<s> ^flags.run-mode ongoing)` under `competencies v2.49+`.
2. **Hidden information must never reach `^io.input-link` (`D-03a`):**
   - Project only observable sensors/percepts onto `^io.input-link`.
3. **Mirror the environment (`D-18`) and update persistent structures in place (`D-16`):**
   - Update mutable WME values in place rather than deleting/rebuilding the entire input-link each cycle.
4. **Keep `agent/load-agent.soar` as the ONLY `.soar` file at the top of `agent/`:**
   - Nest all VisualSoar subprojects inside subfolders (`agent/<name>/<name>.soar`) so `soar-env-factory`'s `find_agent_root("agent")` unambiguously discovers `agent/load-agent.soar`.

## Running Registered vs. Project-Local Environments

- **For environments already registered in `.dependencies/soar-env-factory/`** (`mastermind`, `minesweeper`, `sudoku`):
  ```bash
  python3 scripts/soar_env.py python3 .dependencies/soar-env-factory/run     --environment mastermind --seed 1234 --srand 7 --agent-dir agent
  ```
- **For a new project-local environment in `environment/` (do NOT edit or monkey-patch `.dependencies/soar-env-factory/harness/registry.py`):**
  Subclass `harness.adapter.EnvironmentAdapter` in `environment/adapter.py` (setting `output_command = "command"`) and wire it to `SoarClient` + `SoarEnvConnector` in `environment/run.py` invoked via `python3 scripts/soar_env.py python3 environment/run.py` (`soar_env.py` puts the project root, `.dependencies/soar-env-factory`, `pysoarlib`, and `SOAR_HOME` on `PYTHONPATH` automatically):
  ```python
  from pathlib import Path
  from pysoarlib.Config import Config
  from pysoarlib.SoarClient import SoarClient
  from harness.connector import SoarEnvConnector
  from environment.adapter import MyEnvironmentAdapter

  adapter = MyEnvironmentAdapter()   # subclass defines `output_command = "command"`
  adapter.reset(seed=1234)
  client = SoarClient(config=Config(
      agent_name="agent",
      agent_source=Path("agent/load-agent.soar"),
      source_output="none",
      spawn_debugger=False,
      write_to_stdout=False,
      kernel_port=0,                 # 0 avoids port-12121 collisions in batch runs; use 12121 for live MCP debug
  ))
  connector = SoarEnvConnector(client, adapter, max_decisions=8000)
  client.add_connector("env", connector)
  client.connect()
  try:
      client.execute_command("srand 7", False)
      client.agent.RunSelf(8000)
  finally:
      client.kill()
  ```
