#!/usr/bin/env python3
"""Unified verification & drift-tracking gate (shared by local workflow, skills, and GitHub Actions CI).

Supports BOTH deterministic `agentgen` agents AND hand-editing / modest MCP debugging fixes:
  - Hard errors (`exit 1` — genuinely broken state):
      1. `agent/` root layout broken (`load-agent.soar` must be sole `.soar` directly in `agent/`).
      2. Broken VisualSoar v6 `.vsa.json` schema (would crash `VisualSoar.jar` or `soar` MCP) or unlisted
         orphan `.soar` files inside `agent/<name>/<name>/` that are not sourced (`VS-PRJ-007`).
      3. `_firstload.soar` or `_readme.soar` containing `sp {` productions (`VS-PRJ-005/006`).
      4. `soar` MCP datamap validation error, `SOAR_HOME` load/syntax error, or failing `tests/run_tests.py`.
  - Tracked hand-edit / codegen drift (`exit 0` by default so VisualSoar & MCP debugging fixes work smoothly;
    pass `--strict-codegen` to fail CI on unlifted drift when cutting a pure-codegen milestone):
      1. Direct hand edits in `<name>-rules.soar` relative to fresh `design/` `agentgen` output (`build.py --diff`).
      2. Hand-authored `.soar` rule files outside `input.soar`/`output.soar` (e.g. VisualSoar operator files,
         `elaborations/*.soar`, or `_escape-*.soar`), showing whether each is linked to a `G-n` Open Gap in
         `spec/spec.md` or ready to be lifted into `design/` / upstream Issues.

Also writes a clean Markdown report to `$GITHUB_STEP_SUMMARY` when running in GitHub Actions!

Usage:
    python3 scripts/check.py                   # Verify validity, tests, & report any hand-edit drift (exit 0 if valid)
    python3 scripts/check.py --strict-codegen  # Also require zero unlifted hand-edit drift (exit 1 on drift)
    python3 scripts/check.py --skip-tests      # Run static, schema, MCP, & load checks without tests/run_tests.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from initialize import (
    DEPS_DIR,
    ROOT,
    find_node_and_npm,
    load_dotenv_local,
    reconfigure_utf8_stdio,
    resolve_soar_home,
    verify_soar_load,
)
from provenance_report import PROVENANCE_MD, collect_provenance, render_provenance_markdown, write_provenance_markdown
from soar_env import build_unified_env
from wrap_vsa_project import ALLOWED_EDGE_KEYS, ALLOWED_VERTEX_KEYS

PROV_PATH = ROOT / "provenance.json"
AGENT_DIR = ROOT / "agent"
SPEC_MD = ROOT / "spec" / "spec.md"
LOCAL_CONV_MD = ROOT / "conventions" / "LOCAL-CONVENTIONS.md"

SP_BLOCK_RE = re.compile(r"(?ms)^\s*sp\s*\{.*?\n\}")
GAP_ID_RE = re.compile(r"\b(G-[A-Za-z0-9_-]+)\b")
SHORTCOMING_LAYER_RE = re.compile(
    r"(?mi)^\s*#\s*Shortcoming-Layer:\s*(conventions|competencies|agentgen|local-conventions)\s*$"
)
ENTAILED_WORK_RE = re.compile(r"(?mi)^\s*#\s*Entailed-Work:\s*(.+?)\s*$")


def parse_shortcoming_attribution(text: str) -> tuple[str | None, str | None]:
    m_layer = SHORTCOMING_LAYER_RE.search(text)
    m_work = ENTAILED_WORK_RE.search(text)
    layer = m_layer.group(1).lower() if m_layer else None
    work = m_work.group(1).strip() if m_work else None
    if work and work.startswith("<") and work.endswith(">"):
        work = None
    return layer, work


def extract_candidate_upstream_conventions() -> list[str]:
    if not LOCAL_CONV_MD.is_file():
        return []
    txt = LOCAL_CONV_MD.read_text(encoding="utf-8")
    in_cand = False
    items: list[str] = []
    for raw in txt.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            in_cand = "candidate-upstream" in line.lower()
            continue
        if not in_cand or not line.startswith("|"):
            continue
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) < 2 or cols[0].lower() in ("id", "---", "") or set(cols[0]) <= {"-"}:
            continue
        if cols[0].startswith("<!--") or cols[0] == "_none_":
            continue
        items.append(f"`conventions/LOCAL-CONVENTIONS.md` candidate-upstream `{cols[0]}`: {cols[1]}")
    return items


def strip_soar_comments(text: str) -> str:
    return "\n".join(line.split("#", 1)[0] for line in text.splitlines())


def extract_documented_gaps() -> set[str]:
    if not SPEC_MD.is_file():
        return set()
    return set(GAP_ID_RE.findall(SPEC_MD.read_text(encoding="utf-8")))


def validate_vsa_schema(vsa_path: Path) -> list[str]:
    errs: list[str] = []
    data = json.loads(vsa_path.read_text(encoding="utf-8"))
    if set(data.keys()) != {"version", "datamap", "layout"} or data.get("version") != "6":
        errs.append(f"{vsa_path.relative_to(ROOT)}: top-level keys must be strictly version='6', datamap, layout")
        return errs

    dm = data["datamap"]
    extra_dm = set(dm.keys()) - {"rootId", "vertices"}
    if extra_dm:
        errs.append(f"{vsa_path.relative_to(ROOT)}: VisualSoar.jar forbids extra datamap keys: {sorted(extra_dm)}")

    for v in dm.get("vertices", []):
        vt = v.get("type")
        allowed = ALLOWED_VERTEX_KEYS.get(vt)
        if not allowed:
            errs.append(f"{vsa_path.relative_to(ROOT)}: unknown vertex type {vt!r}")
            continue
        extra_v = set(v.keys()) - allowed
        if extra_v:
            errs.append(f"{vsa_path.relative_to(ROOT)}: vertex {v.get('id')} has unsupported keys {sorted(extra_v)}")
        for e in v.get("outEdges", []) if vt == "SOAR_ID" else []:
            extra_e = set(e.keys()) - ALLOWED_EDGE_KEYS
            if extra_e:
                errs.append(f"{vsa_path.relative_to(ROOT)}: edge {e.get('name')} has unsupported keys {sorted(extra_e)}")

    layout = data["layout"]
    if layout.get("type") == "OPERATOR_ROOT" and "dmId" in layout:
        errs.append(f"{vsa_path.relative_to(ROOT)}: OPERATOR_ROOT must not contain 'dmId' (breaks VisualSoar.jar)")
    return errs


def inspect_agent_files(
    agent_name: str, inner_dir: Path, documented_gaps: set[str]
) -> tuple[list[str], list[str]]:
    """Return `(hard_errors, drift_notes)` across all `.soar` files in `agent/<name>/<name>/`."""
    hard_errs: list[str] = []
    drift_notes: list[str] = []

    source_file = inner_dir / f"{agent_name}_source.soar"
    sourced_text = source_file.read_text(encoding="utf-8") if source_file.is_file() else ""

    for sf in sorted(inner_dir.rglob("*.soar")):
        rel_in_proj = sf.relative_to(inner_dir).as_posix()
        fn = sf.name
        if fn.endswith("_source.soar"):
            continue

        raw = sf.read_text(encoding="utf-8")
        uncommented = strip_soar_comments(raw)
        sp_count = len(re.findall(r"(?m)^\s*sp\s*\{", uncommented))

        # Check orphan top-level .soar files not sourced by <agent>_source.soar (VS-PRJ-007)
        if "/" not in rel_in_proj and source_file.is_file() and fn not in sourced_text:
            hard_errs.append(
                f"{sf.relative_to(ROOT)}: orphan `.soar` file is not sourced in `{source_file.name}` "
                f"(run `python3 scripts/wrap_vsa_project.py {agent_name}` or update via VisualSoar / `soar` MCP)."
            )

        if fn in ("_firstload.soar", "_readme.soar"):
            if sp_count > 0:
                hard_errs.append(f"{sf.relative_to(ROOT)}: `{fn}` may only hold settings/comments, never `sp` productions (VS-PRJ-005/006).")
        elif fn == f"{agent_name}-rules.soar":
            continue
        elif fn in ("input.soar", "output.soar"):
            blocks = SP_BLOCK_RE.findall(uncommented)
            non_io = [b for b in blocks if not re.search(r"\^(?:io|input-link|output-link)\b", b)]
            if non_io:
                drift_notes.append(
                    f"`{rel_in_proj}` contains {len(non_io)} production(s) not touching `^io` — consider lifting task logic into `design/`."
                )
        elif fn.startswith("_escape-") or sp_count > 0:
            layer, entailed = parse_shortcoming_attribution(raw)
            if not layer or not entailed:
                hard_errs.append(
                    f"{sf.relative_to(ROOT)}: downstream rule file outside `{agent_name}-rules.soar`/`input.soar`/`output.soar` "
                    f"must attribute its upstream shortcoming at the top of the file:\n"
                    f"  # Shortcoming-Layer: conventions | competencies | agentgen | local-conventions\n"
                    f"  # Entailed-Work: <what upstream convention, library rule, or compiler change retires this>"
                )
            else:
                top_comments = "\n".join(ln for ln in raw.splitlines()[:25] if ln.lstrip().startswith("#"))
                cited = set(GAP_ID_RE.findall(top_comments)) & documented_gaps
                gap_tag = f" [Gap {', '.join(sorted(cited))}]" if cited else ""
                drift_notes.append(
                    f"[{layer}]{gap_tag} `{rel_in_proj}` ({sp_count} rule(s)) -> Entailed work: {entailed}"
                )

    return hard_errs, drift_notes


def run_mcp_validation_if_available(vsa_path: Path) -> tuple[str, list[str]]:
    mcp_js = DEPS_DIR / "soar-code-extension" / "dist" / "mcpServer.js"
    node, _ = find_node_and_npm()
    if not mcp_js.is_file() or not node:
        return "skipped (mcpServer.js or node not present)", []
    ver = subprocess.run([node, "-p", "process.versions.node.split('.')[0]"], capture_output=True, text=True)
    if ver.returncode != 0 or int(ver.stdout.strip()) < 22:
        return "skipped (Node 22+ required)", []

    js = r"""
const { spawn } = require("child_process");
const vsaPath = process.env.CHECK_VSA_PATH;
const p = spawn(process.execPath, [process.env.CHECK_MCP_JS], { stdio: ["pipe", "pipe", "pipe"] });
const nl = "\n";
let buf = "";
let sentFollowups = false;
const responses = new Map();

p.stdout.on("data", d => {
  buf += d.toString();
  const lines = buf.split(nl);
  buf = lines.pop();
  for (const line of lines) {
    if (!line.trim()) continue;
    const msg = JSON.parse(line);
    if (msg.id) responses.set(msg.id, msg);
    if (msg.id === 1 && !sentFollowups) {
      sentFollowups = true;
      p.stdin.write(JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized" }) + nl);
      p.stdin.write(JSON.stringify({ jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "datamap_check_integrity", arguments: { projectFile: vsaPath } } }) + nl);
      p.stdin.write(JSON.stringify({ jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "project_validate_soar_files_against_datamap", arguments: { projectFile: vsaPath } } }) + nl);
    }
    if (responses.has(2) && responses.has(3)) {
      p.kill();
      for (const id of [2, 3]) {
        const r = responses.get(id);
        if (r.error || (r.result && r.result.isError)) {
          console.error(JSON.stringify(r));
          process.exit(1);
        }
      }
      const valPayload = JSON.parse(responses.get(3).result.content[0].text);
      if (!valPayload.ok) {
        console.error(JSON.stringify(valPayload));
        process.exit(1);
      }
      console.log(JSON.stringify(valPayload.result));
      process.exit(0);
    }
  }
});
p.stdin.write(JSON.stringify({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2024-11-05", capabilities: {}, clientInfo: { name: "check", version: "1.0" } } }) + nl);
setTimeout(() => { console.error("MCP validation timed out"); p.kill(); process.exit(1); }, 20000);
"""
    # Work around soar-code-extension's `collectSoarFilesFromLayout` omitting `OPERATOR_ROOT.folder`
    # when resolving relative `.soar` file paths in standalone MCP mode (without mutating `.vsa.json`).
    vsa_raw = json.loads(vsa_path.read_text(encoding="utf-8"))
    vsa_for_mcp = json.loads(json.dumps(vsa_raw))
    root_folder = vsa_for_mcp.get("layout", {}).get("folder", "")

    def _prefix_layout_files(node: dict, prefix: str) -> None:
        cur_prefix = f"{prefix}/{node['folder']}" if prefix and node.get("folder") else (node.get("folder") or prefix)
        if node.get("file"):
            is_hl = node.get("type") in ("HIGH_LEVEL_OPERATOR", "HIGH_LEVEL_FILE_OPERATOR", "HIGH_LEVEL_IMPASSE_OPERATOR")
            f_base = prefix if is_hl else cur_prefix
            if f_base and not str(node["file"]).startswith(f_base + "/"):
                node["file"] = f"{f_base}/{node['file']}"
        for ch in node.get("children", []) or []:
            if isinstance(ch, dict):
                _prefix_layout_files(ch, cur_prefix)

    if root_folder:
        _prefix_layout_files(vsa_for_mcp["layout"], "")

    tmp_vsa = vsa_path.parent / f".mcp-validate-{os.getpid()}.vsa.json"
    tmp_vsa.write_text(json.dumps(vsa_for_mcp), encoding="utf-8")
    try:
        env = os.environ.copy()
        env["CHECK_VSA_PATH"] = str(tmp_vsa.resolve())
        env["CHECK_MCP_JS"] = str(mcp_js.resolve())
        res = subprocess.run([node, "-e", js], env=env, capture_output=True, text=True)
    finally:
        tmp_vsa.unlink(missing_ok=True)
    if res.returncode != 0:
        raise RuntimeError(f"Soar MCP validation failed on {vsa_path.relative_to(ROOT)}:\n{res.stderr or res.stdout}")
    dm_notices: list[str] = []
    if res.stdout.strip():
        val_res = json.loads(res.stdout.strip().splitlines()[-1])
        total_issues = int(val_res.get("totalIssues", 0))
        if total_issues > 0:
            by_file = val_res.get("issuesByFile", {})
            sample: list[str] = []
            for fn, items in list(by_file.items())[:3]:
                for it in items[:2]:
                    sample.append(f"{fn}:{it.get('line')} `{it.get('attributePath')}`")
            preview = f" ({'; '.join(sample)})" if sample else ""
            dm_notices.append(
                f"Soar MCP `project_validate_soar_files_against_datamap` reported {total_issues} undeclared/mismatched "
                f"datamap reference(s) across {val_res.get('filesWithIssues', 0)} file(s){preview} — sync `.vsa.json` via `datamap_*`."
            )
            return f"ok ({total_issues} datamap notice(s) tracked)", dm_notices
    return "ok (datamap_check_integrity + project_validate_soar_files_against_datamap: 0 file issues)", dm_notices


def write_step_summary(lines: list[str]) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def main() -> int:
    reconfigure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip-tests", action="store_true", help="Skip running tests/run_tests.py")
    ap.add_argument("--strict-codegen", action="store_true", help="Fail (exit 1) if any unlifted hand-edit drift exists")
    ap.add_argument(
        "--release",
        action="store_true",
        help="Require clean, released provenance.json dependency checkouts (enabled automatically in GitHub Actions)",
    )
    args = ap.parse_args()
    enforce_released_deps = args.release or args.strict_codegen or os.environ.get("GITHUB_ACTIONS") == "true"

    # Gate 1: Top-level agent/ root check
    top_soars = sorted(p.name for p in AGENT_DIR.glob("*.soar"))
    if top_soars != ["load-agent.soar"]:
        print(
            f"ERROR [Gate 1]: `agent/` must contain ONLY `load-agent.soar` at top level (found {top_soars}).\n"
            f"  Keep the VisualSoar project nested inside `agent/<agent-name>/`.",
            file=sys.stderr,
        )
        return 1

    prov = json.loads(PROV_PATH.read_text(encoding="utf-8"))
    assert "dependencies" in prov, "provenance.json missing `dependencies`"

    vsa_files = sorted(AGENT_DIR.rglob("*.vsa.json"))
    agent_cfg = prov.get("agent")

    if not agent_cfg and not vsa_files:
        print("[check] Template skeleton clean (load-agent.soar sole root; no agent authored yet).")
        return 0

    if len(vsa_files) != 1:
        print(
            f"ERROR [Gate 1]: Expected ONE VisualSoar project (`VS-PRJ-001`) under `agent/`, found {len(vsa_files)}: "
            f"{[str(p.relative_to(ROOT)) for p in vsa_files]}",
            file=sys.stderr,
        )
        return 1

    expected_vsa = vsa_files[0]
    name = agent_cfg["name"].strip() if agent_cfg and "name" in agent_cfg else expected_vsa.stem
    mode = agent_cfg.get("mode", "visualsoar").strip() if agent_cfg else "visualsoar"

    # Gate 1b: Upstream pipeline artifacts (`environment/INTERFACE.md`, `spec/spec.md`, `spec/options.json`)
    env_py_files = sorted(p for p in (ROOT / "environment").rglob("*.py")) if (ROOT / "environment").is_dir() else []
    if env_py_files and not (ROOT / "environment" / "INTERFACE.md").is_file():
        print(
            "ERROR [Gate 1b - Pipeline Artifacts]: `environment/` contains Python code, so `environment/INTERFACE.md` "
            "is required (documenting the `^io.input-link` and `^io.output-link` contract; see `interface-environment`).",
            file=sys.stderr,
        )
        return 1
    if not SPEC_MD.is_file():
        print(
            "ERROR [Gate 1b - Pipeline Artifacts]: Missing `spec/spec.md` (run `/specify` to record clauses, assumptions, "
            "test scenarios, and any `G-n` gaps before building the agent).",
            file=sys.stderr,
        )
        return 1
    options_json = ROOT / "spec" / "options.json"
    if not options_json.is_file():
        print(
            "ERROR [Gate 1b - Pipeline Artifacts]: Missing `spec/options.json` (run `/specify` to record search/competency options).",
            file=sys.stderr,
        )
        return 1
    try:
        json.loads(options_json.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR [Gate 1b - Pipeline Artifacts]: `spec/options.json` is not valid JSON: {exc}", file=sys.stderr)
        return 1

    if mode not in ("worldspec-py", "worldspec-json", "rosiegen", "visualsoar"):
        print(
            f"ERROR [Gate 2]: Unsupported `provenance.json` agent mode {mode!r} "
            f"(expected 'worldspec-py', 'worldspec-json', or 'rosiegen').",
            file=sys.stderr,
        )
        return 1
    if mode == "visualsoar" and os.environ.get("SOAR_HUMAN_VISUALSOAR") != "1":
        print(
            "ERROR [Gate 2 - WorldSpec Required]: Verification requires a `design/` WorldSpec model "
            "(`worldspec-py`, `worldspec-json`, or `rosiegen` in `provenance.json` compiled via `scripts/build.py`).\n"
            "  Coding agents must NEVER set `visualsoar` mode or set `SOAR_HUMAN_VISUALSOAR` to bypass `WorldSpec`.",
            file=sys.stderr,
        )
        return 1

    # Gate 2: VisualSoar v6 Jackson schema check
    schema_errs = validate_vsa_schema(expected_vsa)
    if schema_errs:
        for e in schema_errs:
            print(f"ERROR [Gate 2 - VSA Schema]: {e}", file=sys.stderr)
        return 1
    print(f"[check] Gate 1 & VSA Schema: OK ({expected_vsa.relative_to(ROOT)})")

    drift_items: list[str] = []
    if mode == "visualsoar":
        drift_items.append(f"Project `{name}` is in human `visualsoar` mode.")

    # Gate 2b: Compare against deterministic `agentgen` output & run worldcheck / check_derived
    if mode != "visualsoar" and (DEPS_DIR / "agentgen").is_dir():
        d_res = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build.py"), "--diff"],
            capture_output=True,
            text=True,
        )
        if d_res.returncode == 0:
            print(f"[check] Gate 2 (agentgen reproducibility): EXACT MATCH with `design/`")
        elif d_res.returncode == 2:
            rules_file_for_attr = AGENT_DIR / name / name / f"{name}-rules.soar"
            raw_rules = rules_file_for_attr.read_text(encoding="utf-8") if rules_file_for_attr.is_file() else ""
            layer, entailed = parse_shortcoming_attribution(raw_rules)
            if not layer or not entailed:
                print(
                    f"ERROR [Gate 2b - Unattributed Downstream Edit]: `{name}-rules.soar` differs from `design/` output.\n"
                    f"  Either lift your fix into `design/` and run `python3 scripts/build.py --force`, or record why an upstream\n"
                    f"  layer could not generate it at the top of `{name}-rules.soar`:\n"
                    f"    # Shortcoming-Layer: conventions | competencies | agentgen | local-conventions\n"
                    f"    # Entailed-Work: <what upstream convention, library rule, or compiler change retires this>",
                    file=sys.stderr,
                )
                return 1
            diff_preview = "\n".join("    " + ln for ln in d_res.stdout.splitlines()[:25])
            drift_items.append(
                f"[{layer}] `{name}-rules.soar` hand-edit -> Entailed work: {entailed}\n{diff_preview}"
            )
            print(f"[check] Gate 2 (agentgen reproducibility): [ATTRIBUTED DRIFT in {name}-rules.soar -> {layer}]")
        else:
            print(d_res.stderr or d_res.stdout, file=sys.stderr)
            return 1

        rules_file = AGENT_DIR / name / name / f"{name}-rules.soar"
        if rules_file.is_file():
            bin_ext = ".exe" if os.name == "nt" else ""
            wc = DEPS_DIR / "agentgen" / "agentgen" / ".lake" / "build" / "bin" / f"worldcheck{bin_ext}"
            if wc.is_file():
                wc_res = subprocess.run([str(wc), "--task", str(rules_file)], capture_output=True, text=True)
                if wc_res.returncode != 0:
                    drift_items.append(f"`worldcheck --task` reported convention findings on `{name}-rules.soar`:\n    {wc_res.stdout.strip()}")
                else:
                    print("[check] worldcheck --task: 0 violations")
            cd = DEPS_DIR / "agentgen" / "worldgen" / "check_derived.py"
            if cd.is_file():
                cd_res = subprocess.run([sys.executable, str(cd), str(rules_file)], capture_output=True, text=True)
                if cd_res.returncode != 0:
                    drift_items.append(f"`check_derived.py` notice on `{name}-rules.soar`: {cd_res.stdout.strip() or cd_res.stderr.strip()}")

    # Gate 3: Inspect all `.soar` files in `agent/<name>/<name>/`
    documented_gaps = extract_documented_gaps()
    inner_dir = expected_vsa.parent / name
    hard_errs, file_drift = inspect_agent_files(name, inner_dir, documented_gaps)
    if hard_errs:
        for e in hard_errs:
            print(f"ERROR [Gate 3 - Project Integrity]: {e}", file=sys.stderr)
        return 1
    drift_items.extend(file_drift)

    # Gate 4: Soar MCP datamap validation + SOAR_HOME load check
    mcp_msg, mcp_notices = run_mcp_validation_if_available(expected_vsa)
    drift_items.extend(mcp_notices)
    print(f"[check] Gate 4a (Soar MCP datamap check): {mcp_msg}")

    dotenv = load_dotenv_local()
    try:
        soar_bin = resolve_soar_home(dotenv)
    except RuntimeError:
        soar_bin = None
    if soar_bin is not None and (DEPS_DIR / "competencies").is_dir():
        load_msg = verify_soar_load(soar_bin)
        print(f"[check] Gate 4b (SOAR_HOME load check): {load_msg}")

    # Gate 5: Deterministic tests/ runner
    if not args.skip_tests:
        test_runner = ROOT / "tests" / "run_tests.py"
        if test_runner.is_file() and soar_bin is not None:
            env = build_unified_env()
            t_res = subprocess.run([sys.executable, str(test_runner)], env=env)
            if t_res.returncode != 0:
                return 1
            print("[check] Gate 5 (tests/run_tests.py): PASSED")
        elif not test_runner.is_file():
            drift_items.append("`tests/run_tests.py` not created yet — add deterministic CLI scenario tests.")

    drift_items.extend(extract_candidate_upstream_conventions())

    # Gate 6: Provenance integrity & PROVENANCE.md refresh/verification
    prov_data = collect_provenance()
    unreleased_deps = [d for d in prov_data["dependencies"] if d["status"] in ("local-override", "dirty", "skew")]
    if unreleased_deps and enforce_released_deps:
        details = ", ".join(f"{d['name']}={d['status']}" for d in unreleased_deps)
        print(
            f"ERROR [Gate 6 - Provenance (Release/CI Mode)]: Unreleased `.dependencies/` active ({details}).\n"
            "  Run `python3 scripts/initialize.py --clear-local-deps` and pin committed releases in `provenance.json` before releasing.",
            file=sys.stderr,
        )
        return 1
    if unreleased_deps or not PROVENANCE_MD.is_file():
        write_provenance_markdown()
    verified_cnt = sum(1 for d in prov_data["dependencies"] if d["status"] == "verified")
    total_cnt = len(prov_data["dependencies"])
    if unreleased_deps:
        ov_summary = ", ".join(f"{d['name']} ({d['status']})" for d in unreleased_deps)
        print(f"[check] Gate 6 (Provenance): LOCAL-DEV-OVERRIDE active [{ov_summary}] — stamped warning in `PROVENANCE.md`")
    else:
        print(f"[check] Gate 6 (Provenance): {verified_cnt}/{total_cnt} local `.dependencies/` verified; `PROVENANCE.md` ready")

    # Print & export clear Provenance + Entailed Upstream Work Summary
    summary_md = [render_provenance_markdown(prov_data), f"### Agent Verification Summary (`{name}`)"]
    if drift_items:
        print("\n=== [ENTAILED UPSTREAM WORK / HAND-EDIT INVENTORY] ===")
        summary_md.append("\n**Entailed Upstream Work / Attributed Hand-Edits:**")
        for item in drift_items:
            print(f"  - {item}")
            summary_md.append(f"- {item}")
        write_step_summary(summary_md)
        if args.strict_codegen:
            print("\nERROR: `--strict-codegen` is enabled and entailed upstream work / hand-edit drift remains.", file=sys.stderr)
            return 1
    else:
        summary_md.append("\n- 100% reproducible `agentgen` output, 0 unlifted hand edits, all gates passed.")
        write_step_summary(summary_md)

    print(f"\n[check] VALIDATION PASSED for `{name}` ({len(drift_items)} entailed-work/drift item(s) tracked).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
