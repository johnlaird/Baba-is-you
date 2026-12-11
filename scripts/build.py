#!/usr/bin/env python3
"""Canonical deterministic builder for this Soar agent project (`design/` -> `agent/<agent>/`).

Compiles `design/` deterministically via `.dependencies/agentgen/`, applies `convpass.py`, writes
`design/rendered-english.md`, and syncs `agent/<name>/<name>.vsa.json` (`VS-PRJ-001`) while preserving
all VisualSoar layout edits, `input.soar` / `output.soar` (`IO-024`), `_escape-*.soar` (`VS-FIL-006`),
and hand-authored operator/elaboration files.

Hand-edit protection:
  `build.py` records the SHA-256 of the generated `<name>-rules.soar` in `design/.generated-rules.sha256`.
  If someone made a hand edit directly inside `<name>-rules.soar` (e.g. during VisualSoar or live MCP
  debugging), `build.py` refuses to silently clobber that fix unless `--force` is passed after lifting
  the fix into `design/` (or moving it to a separate `.soar` file).

Supported `"agent"` block modes in `provenance.json`:
  - `"worldspec-py"`   : `spec_py` + `world_file`
  - `"worldspec-json"` : `worldspec_json`
  - `"rosiegen"`       : `rosiegen_task` + `world_file`

Usage:
    python3 scripts/build.py                 # Compile design/ -> agent/<name>/ (protects unlifted hand edits)
    python3 scripts/build.py --force         # Overwrite <name>-rules.soar even if hand-edited locally
    python3 scripts/build.py --diff          # Exit 0 if <name>-rules.soar matches design/, else print diff & exit 2
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from initialize import reconfigure_utf8_stdio
from provenance_report import render_provenance_markdown, write_provenance_markdown
from wrap_vsa_project import sync_vsa_project

ROOT = Path(__file__).resolve().parent.parent
DEPS = ROOT / ".dependencies"
PROV_PATH = ROOT / "provenance.json"
HASH_STAMP = ROOT / "design" / ".generated-rules.sha256"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compile_rules_to_file(agent_cfg: dict[str, str], out_soar: Path, emit_lean_export: bool = False) -> str:
    ag_repo = DEPS / "agentgen"
    wg_dir = ag_repo / "worldgen"
    if not wg_dir.is_dir():
        raise RuntimeError(".dependencies/agentgen is missing; run `python3 scripts/initialize.py` first.")

    mode = agent_cfg["mode"]
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(wg_dir) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

    with tempfile.TemporaryDirectory(prefix="agentgen_build_") as td:
        td_path = Path(td)
        if mode == "worldspec-py":
            spec_py = (ROOT / agent_cfg["spec_py"]).resolve()
            world_file = (ROOT / agent_cfg["world_file"]).resolve()
            if not spec_py.is_file():
                raise FileNotFoundError(f"Missing spec_py: {spec_py}")
            if not world_file.is_file():
                raise FileNotFoundError(f"Missing world_file: {world_file}")
            if emit_lean_export:
                lean_out = spec_py.parent / f"{agent_cfg['name']}.lean"
                subprocess.run(
                    [sys.executable, str(wg_dir / "worldspec_py.py"), str(spec_py), "lean", str(lean_out)],
                    env=env,
                    check=True,
                    capture_output=True,
                )
            ws_json = td_path / "worldspec.json"
            subprocess.run(
                [sys.executable, str(wg_dir / "worldspec_py.py"), str(spec_py), "json", str(world_file), str(ws_json)],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                [sys.executable, str(wg_dir / "spec_backend.py"), str(ws_json), str(out_soar)],
                env=env,
                check=True,
            )
        elif mode == "worldspec-json":
            ws_json = (ROOT / agent_cfg["worldspec_json"]).resolve()
            if not ws_json.is_file():
                raise FileNotFoundError(f"Missing worldspec_json: {ws_json}")
            subprocess.run(
                [sys.executable, str(wg_dir / "spec_backend.py"), str(ws_json), str(out_soar)],
                env=env,
                check=True,
            )
        elif mode == "rosiegen":
            bin_ext = ".exe" if os.name == "nt" else ""
            rosiegen = ag_repo / "agentgen" / ".lake" / "build" / "bin" / f"rosiegen{bin_ext}"
            if not rosiegen.is_file():
                raise RuntimeError(f"Lean rosiegen binary not built at {rosiegen}; run `python3 scripts/initialize.py`.")
            task_name = agent_cfg["rosiegen_task"]
            world_file = (ROOT / agent_cfg["world_file"]).resolve()
            subprocess.run(
                [str(rosiegen), "compile", task_name, str(world_file), str(out_soar)],
                check=True,
            )
        else:
            raise ValueError(f"Unsupported codegen mode: {mode!r}")

    subprocess.run(
        [sys.executable, str(wg_dir / "convpass.py"), str(out_soar)],
        env=env,
        check=True,
    )

    text = out_soar.read_text(encoding="utf-8")
    hdr_lines = [ln.lstrip("# ").rstrip() for ln in text.splitlines() if ln.startswith("#")]
    return "\n".join(hdr_lines[:30]).strip() + "\n"


def main() -> int:
    reconfigure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force", action="store_true", help="Overwrite <name>-rules.soar even if hand-edited since last build")
    ap.add_argument("--diff", action="store_true", help="Compare committed <name>-rules.soar against fresh agentgen output (exit 2 on hand-edit drift)")
    args = ap.parse_args()

    prov = json.loads(PROV_PATH.read_text(encoding="utf-8"))
    agent_cfg = prov.get("agent")
    if not agent_cfg:
        print("[build] No `agent` section configured in provenance.json yet (template skeleton).")
        return 0

    name = agent_cfg["name"].strip()
    mode = agent_cfg["mode"].strip()

    if mode == "visualsoar":
        if not args.diff:
            vsa_path = sync_vsa_project(name, None)
            prov_md = write_provenance_markdown()
            print(f"[build] Synced hand-authored VisualSoar project: {vsa_path.relative_to(ROOT)} & wrote {prov_md.relative_to(ROOT)}")
        return 0

    target_rules = ROOT / "agent" / name / name / f"{name}-rules.soar"

    if args.diff:
        if not target_rules.is_file():
            print(f"ERROR: Expected rules file missing: {target_rules.relative_to(ROOT)}", file=sys.stderr)
            return 1
        with tempfile.TemporaryDirectory(prefix="agentgen_diff_") as td:
            fresh = Path(td) / f"{name}-rules.soar"
            compile_rules_to_file(agent_cfg, fresh, emit_lean_export=False)
            want_lines = fresh.read_text(encoding="utf-8").splitlines(keepends=True)
            have_lines = target_rules.read_text(encoding="utf-8").splitlines(keepends=True)
            if want_lines == have_lines:
                print(f"[build --diff] Exact match: {target_rules.relative_to(ROOT)} == deterministic `agentgen` output.")
                return 0
            udiff = "".join(
                difflib.unified_diff(
                    want_lines,
                    have_lines,
                    fromfile="agentgen (design/)",
                    tofile=str(target_rules.relative_to(ROOT)),
                    n=2,
                )
            )
            print(udiff)
            return 2

    # Protect unlifted hand edits in <name>-rules.soar unless --force is passed, while still
    # syncing <name>_source.soar, <name>.vsa.json, and PROVENANCE.md (so adding input.soar /
    # output.soar / _escape-*.soar never blocks!).
    preserve_existing_rules = False
    if target_rules.is_file() and HASH_STAMP.is_file() and not args.force:
        recorded_hash = HASH_STAMP.read_text(encoding="utf-8").strip()
        current_hash = sha256_text(target_rules.read_text(encoding="utf-8"))
        if recorded_hash and current_hash != recorded_hash:
            preserve_existing_rules = True
            print(
                f"[build] Preserving local hand edits in {target_rules.relative_to(ROOT)} "
                f"(run `python3 scripts/build.py --diff` to inspect, or pass `--force` to overwrite from `design/`)."
            )

    if not preserve_existing_rules:
        target_rules.parent.mkdir(parents=True, exist_ok=True)
        summary = compile_rules_to_file(agent_cfg, target_rules, emit_lean_export=True)
        HASH_STAMP.parent.mkdir(parents=True, exist_ok=True)
        HASH_STAMP.write_text(sha256_text(target_rules.read_text(encoding="utf-8")) + "\n", encoding="utf-8")
    else:
        hdr_lines = [ln.lstrip("# ").rstrip() for ln in target_rules.read_text(encoding="utf-8").splitlines() if ln.startswith("#")]
        summary = "\n".join(hdr_lines[:30]).strip() + "\n"

    vsa_path = sync_vsa_project(name, target_rules)
    prov_md = write_provenance_markdown()
    rendered_md = ROOT / "design" / "rendered-english.md"
    rendered_md.parent.mkdir(parents=True, exist_ok=True)
    rendered_md.write_text(
        f"# Rendered Task Summary (`{name}`)\n\n{summary}\n---\n\n{render_provenance_markdown()}",
        encoding="utf-8",
    )
    action_word = "Synced" if preserve_existing_rules else "Compiled"
    print(
        f"[build] {action_word} {target_rules.relative_to(ROOT)}, synced {vsa_path.relative_to(ROOT)}, "
        f"& wrote {prov_md.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
