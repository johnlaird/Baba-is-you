#!/usr/bin/env python3
"""Collect, verify, and summarize full MVRP release & runtime provenance.

Answers in one command (and writes `PROVENANCE.md` during `scripts/build.py`):
  1. Which release tag + exact commit SHA of every pipeline repository was used?
  2. Do the materialized `.dependencies/*` checkouts match `provenance.json` cleanly?
  3. Which Soar kernel, Python, Lean 4, and Node.js versions produced/tested this agent?
  4. Was `<agent>-rules.soar` compiled deterministically from `design/` or hand-edited?

Usage:
    python3 scripts/provenance_report.py           # Print Markdown provenance summary
    python3 scripts/provenance_report.py --write   # Write/refresh PROVENANCE.md at repo root
    python3 scripts/provenance_report.py --json    # Print machine-readable JSON
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from initialize import (
    DEPS_DIR,
    LOCAL_OVERRIDES_FILE,
    PROV_FILE,
    ROOT,
    find_lake,
    find_node_and_npm,
    is_link_or_junction,
    load_dotenv_local,
    reconfigure_utf8_stdio,
    resolve_soar_home,
)

HASH_STAMP = ROOT / "design" / ".generated-rules.sha256"
PROVENANCE_MD = ROOT / "PROVENANCE.md"


def _detect_soar_version() -> str:
    dotenv = load_dotenv_local()
    try:
        soar_bin = resolve_soar_home(dotenv)
    except RuntimeError:
        return "not found (set SOAR_HOME)"
    env = os.environ.copy()
    env["SOAR_HOME"] = str(soar_bin)
    env["PYTHONIOENCODING"] = "utf-8"
    ld_key = "DYLD_LIBRARY_PATH" if platform.system() == "Darwin" else "LD_LIBRARY_PATH"
    env[ld_key] = str(soar_bin) + os.pathsep + env.get(ld_key, "")
    env["PATH"] = str(soar_bin) + os.pathsep + env.get("PATH", "")
    code = (
        f"import os, sys; b={str(soar_bin)!r}; "
        "hasattr(os,'add_dll_directory') and os.path.isdir(b) and os.add_dll_directory(b); "
        "sys.path.insert(0, b); "
        "import Python_sml_ClientInterface as s; "
        "k=s.Kernel.CreateKernelInCurrentThread(True, s.Kernel.kSuppressListener); "
        "print(k.GetSoarKernelVersion()); k.Shutdown()"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
    )
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip().splitlines()[-1]
    return "available (version probe skipped)"


def _detect_cmd_version(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip().splitlines()[0]
    return "not installed"


def collect_provenance() -> dict[str, Any]:
    prov = json.loads(PROV_FILE.read_text(encoding="utf-8"))
    local_overrides: dict[str, str] = {}
    if LOCAL_OVERRIDES_FILE.is_file():
        try:
            local_overrides = json.loads(LOCAL_OVERRIDES_FILE.read_text(encoding="utf-8"))
        except Exception:
            local_overrides = {}

    # Collect direct + transitive dependencies (such as conventions)
    all_entries: dict[str, dict[str, str]] = dict(prov.get("dependencies", {}))
    for name in list(all_entries.keys()):
        sub_prov = DEPS_DIR / name / "provenance.json"
        if sub_prov.is_file():
            try:
                sp = json.loads(sub_prov.read_text(encoding="utf-8"))
                for sname, sentry in sp.get("dependencies", {}).items():
                    all_entries.setdefault(sname, sentry)
            except Exception:
                pass
    for ov_name, ov_path in local_overrides.items():
        all_entries.setdefault(ov_name, {"repo": f"local:{ov_name}", "ref": "LOCAL-OVERRIDE", "commit": ""})

    deps_report: list[dict[str, str]] = []

    for name, entry in all_entries.items():
        pinned_ref = entry.get("ref", "")
        pinned_commit = entry.get("commit", "")
        dep_dir = DEPS_DIR / name
        actual_commit = ""
        state = "not-initialized"
        is_override = name in local_overrides or is_link_or_junction(dep_dir)
        if is_override and dep_dir.exists():
            state = "local-override"
            if (dep_dir / ".git").exists():
                head = subprocess.run(
                    ["git", "-c", "core.longpaths=true", "rev-parse", "HEAD"], cwd=str(dep_dir), capture_output=True, text=True
                )
                actual_commit = head.stdout.strip() if head.returncode == 0 else "local-tree"
            else:
                actual_commit = "local-tree"
        elif (dep_dir / ".git").exists():
            head = subprocess.run(
                ["git", "-c", "core.longpaths=true", "rev-parse", "HEAD"], cwd=str(dep_dir), capture_output=True, text=True
            )
            dirty = subprocess.run(
                ["git", "-c", "core.longpaths=true", "diff", "--ignore-cr-at-eol", "--quiet", "HEAD"],
                cwd=str(dep_dir),
                capture_output=True,
                text=True,
            )
            actual_commit = head.stdout.strip() if head.returncode == 0 else ""
            is_dirty = dirty.returncode != 0
            if is_dirty:
                state = "dirty"
            elif pinned_commit and actual_commit.startswith(pinned_commit[:12]):
                state = "verified"
            else:
                state = "skew"

        deps_report.append({
            "name": name,
            "repo": entry.get("repo", ""),
            "ref": pinned_ref,
            "pinned_commit": pinned_commit,
            "actual_commit": actual_commit,
            "status": state,
            "override_path": local_overrides.get(name, ""),
        })

    agent_cfg = prov.get("agent")
    agent_info: dict[str, Any] | None = None
    if agent_cfg:
        ag_name = agent_cfg.get("name", "")
        ag_mode = agent_cfg.get("mode", "")
        rules_p = ROOT / "agent" / ag_name / ag_name / f"{ag_name}-rules.soar"
        codegen_state = "no-rules-file"
        if rules_p.is_file():
            cur_hash = hashlib.sha256(rules_p.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
            rec_hash = HASH_STAMP.read_text(encoding="utf-8").strip() if HASH_STAMP.is_file() else ""
            codegen_state = "exact-agentgen" if (rec_hash and cur_hash == rec_hash) else "contains-hand-edits"
        agent_info = {
            "name": ag_name,
            "mode": ag_mode,
            "codegen_state": codegen_state,
        }

    lake = find_lake()
    node, _ = find_node_and_npm()
    runtimes = {
        "soar_kernel": _detect_soar_version(),
        "python": platform.python_version(),
        "lean_lake": _detect_cmd_version([lake, "--version"]) if lake else "not installed",
        "node": _detect_cmd_version([node, "--version"]) if node else "not installed",
    }

    return {
        "agent": agent_info,
        "dependencies": deps_report,
        "runtimes": runtimes,
    }


def render_provenance_markdown(data: dict[str, Any] | None = None) -> str:
    if data is None:
        data = collect_provenance()

    ag = data.get("agent")
    title_suffix = f" (`{ag['name']}`)" if ag else ""
    unreleased = [d for d in data["dependencies"] if d["status"] in ("local-override", "dirty", "skew")]
    lines = [
        f"# Agent & Pipeline Provenance{title_suffix}",
        "",
    ]
    if unreleased:
        names = ", ".join(f"`{d['name']}` ({d['status']})" for d in unreleased)
        lines.extend([
            f"> **WARNING: LOCAL-DEV-OVERRIDE (unreleased dependencies: {names})** — "
            "Valid for local iteration only; run `python3 scripts/initialize.py --clear-local-deps` and pin released SHAs before merging/releasing.",
            "",
        ])
    lines.extend([
        "Generated from `provenance.json` and verified against `.dependencies/` and local toolchains.",
        "",
    ])

    if ag:
        lines.extend([
            "## Agent Build Summary",
            f"- **Agent:** `{ag['name']}`",
            f"- **Compiler Mode:** `{ag['mode']}`",
            f"- **Generated Rules State:** `{ag['codegen_state']}`",
            "",
        ])

    lines.extend([
        "## Pinned Repository Releases",
        "",
        "| Component | Repository | Release / Ref | Pinned Commit | Checked-Out `.dependencies/` |",
        "|---|---|---|---|---|",
    ])
    for d in data["dependencies"]:
        short_pin = f"`{d['pinned_commit'][:10]}`" if d["pinned_commit"] else "—"
        if d["status"] == "verified":
            chk = f"verified (`{d['actual_commit'][:10]}`)"
        elif d["status"] == "not-initialized":
            chk = "not initialized locally"
        else:
            chk = f"**{d['status']}** (`{d['actual_commit'][:10]}`)"
        lines.append(f"| `{d['name']}` | `{d['repo']}` | `{d['ref']}` | {short_pin} | {chk} |")

    rt = data["runtimes"]
    lines.extend([
        "",
        "## Toolchain & Runtime Versions",
        f"- **Soar Kernel (`SOAR_HOME`):** `{rt['soar_kernel']}`",
        f"- **Python:** `{rt['python']}`",
        f"- **Lean 4 / Lake:** `{rt['lean_lake']}`",
        f"- **Node.js (Soar MCP):** `{rt['node']}`",
        "",
    ])
    return "\n".join(lines)


def write_provenance_markdown() -> Path:
    md = render_provenance_markdown()
    PROVENANCE_MD.write_text(md, encoding="utf-8")
    return PROVENANCE_MD


def main() -> int:
    reconfigure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true", help="Write PROVENANCE.md at the repository root")
    ap.add_argument("--json", action="store_true", help="Emit JSON instead of Markdown")
    args = ap.parse_args()

    data = collect_provenance()
    if args.write:
        out = write_provenance_markdown()
        print(f"[provenance] Wrote {out.relative_to(ROOT)}")
        return 0
    if args.json:
        print(json.dumps(data, indent=2))
        return 0
    print(render_provenance_markdown(data), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
