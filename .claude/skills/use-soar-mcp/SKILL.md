---
name: use-soar-mcp
description: Use the Soar MCP server (.dependencies/soar-code-extension/dist/mcpServer.js) to inspect/edit VisualSoar v6 .vsa.json datamaps and project layouts, validate .soar rules against datamaps, and connect interactively to a live Soar kernel on TCP port 12121.
---

# Using the `soar` MCP Server (`soar-code-extension`)

The `soar` MCP server is configured in `.mcp.json` (Claude Code) and `.vscode/mcp.json` (VS Code) and backed by `.dependencies/soar-code-extension/dist/mcpServer.js` (built/copied automatically when you run full `python3 scripts/initialize.py`; requires Node.js 22+). Always prefer these MCP tools over writing ad-hoc `.vsa.json` scripts or `jshell` harnesses.

## 1. VisualSoar Datamap & Validation Tools (Static Schema on `agent/<name>/<name>.vsa.json`)
- `datamap_get_tree` (`projectFile`, optional `rootVertexId`, `maxDepth`) — Inspect the working-memory schema tree (`S1`, `^io`, `^world`, `^desireds`, operators).
- `datamap_create_attribute_vertex` (`projectFile`, `parentVertexId`, `attributeName`, `type` in `SOAR_ID|ENUMERATION|INTEGER|FLOAT|STRING`, optional `enumChoices`, `comment`) — Add typed WME attributes with valid VisualSoar IDs.
- `datamap_create_linked_attribute_edge` (`projectFile`, `parentVertexId`, `attributeName`, `targetVertexId`) — Link an attribute to an existing `SOAR_ID` vertex.
- `datamap_update_attribute_edge` / `datamap_delete_attribute_edge` — Modify or remove attributes safely.
- `datamap_check_integrity` (`projectFile`) — Check structural integrity of the `.vsa.json` graph.
- `project_validate_soar_files_against_datamap` (`projectFile`) — Validate `.soar` productions in `agent/<name>/` against `agent/<name>/<name>.vsa.json`.

*(Tip: `python3 scripts/wrap_vsa_project.py <name> [rules.soar]` creates a minimal VisualSoar-compatible `agent/<name>/<name>.vsa.json` seeded from `library-datamap.json` with non-VisualSoar metadata keys stripped so both `VisualSoar.jar` and `soar-code-extension` open it cleanly.)*

## 2. VisualSoar Project Layout Tools
- `project_get_active_soar_project` — Discover active `.vsa.json` project.
- `layout_find_nodes`, `layout_add_operator_node`, `layout_add_impasse_operator_node`, `layout_add_production_file_node`, `layout_add_folder_node` — Maintain operator/file hierarchy in `agent/<name>/<name>.vsa.json` + `_source.soar` files without corrupting node IDs.

## 3. Live Kernel Runtime Tools (Port `12121` — Interactive Diagnosis Only)
Start any Soar runner with SML listener port `12121` open (`soar -l`, `Kernel.CreateKernelInNewThread(12121)`, or `soar-env-factory/run --interactive yes --debugger no`), then:
1. `agent_runtime_connect` (`host: "127.0.0.1"`, `port: 12121`)
2. `agent_runtime_list_agents` / `agent_runtime_get_status`
3. `agent_runtime_step_decision_cycles` / `agent_runtime_run_decision_cycles` / `agent_runtime_pause`
4. `agent_runtime_cli_print`, `agent_runtime_cli_preferences`, `agent_runtime_cli_production`, `agent_runtime_cli_epmem`, `agent_runtime_cli_explain_*`, `agent_runtime_exec_cli`
5. `agent_runtime_disconnect` when finished.
