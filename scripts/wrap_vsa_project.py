#!/usr/bin/env python3
"""Create or non-destructively sync the agent's single VisualSoar v6 project (`VS-PRJ-001`):
  - `agent/<agent>/<agent>.vsa.json` (Jackson/VisualSoar-compatible schema seeded from `library-datamap.json`)
  - `agent/<agent>/<agent>.soar`     (`pushd <agent> ; source <agent>_source.soar ; popd`)
  - `agent/<agent>/<agent>/<agent>_source.soar`

Preserves all existing `.vsa.json` datamap edits AND any existing VisualSoar operator/folder layout nodes
(`OPERATOR`, `HIGH_LEVEL_OPERATOR`, `FOLDER`, `elaborations/`, `input.soar`, `output.soar`, `_escape-*.soar`,
or hand-added `.soar` files created in VisualSoar or via `soar` MCP `layout_add_*` tools).

Usage:
    python3 scripts/wrap_vsa_project.py <agent-name> [compiled-rules.soar]
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT_DIR = ROOT / "agent"
LIB_DM = ROOT / ".dependencies" / "competencies" / "soar-library" / "datamaps" / "library-datamap.json"

ALLOWED_VERTEX_KEYS = {
    "SOAR_ID": {"id", "type", "outEdges"},
    "ENUMERATION": {"id", "type", "choices"},
    "INTEGER": {"id", "type", "min", "max"},
    "FLOAT": {"id", "type", "min", "max"},
    "STRING": {"id", "type"},
    "FOREIGN": {"id", "type", "foreignDMPath", "importedVertex"},
}
ALLOWED_EDGE_KEYS = {"name", "toId", "comment", "generated"}


def sanitize_vertex(v: dict) -> dict:
    vtype = v["type"]
    allowed = ALLOWED_VERTEX_KEYS.get(vtype, {"id", "type"})
    clean = {k: v[k] for k in allowed if k in v and v[k] is not None}
    if vtype == "SOAR_ID":
        clean["outEdges"] = [
            {ek: ev for ek, ev in e.items() if ek in ALLOWED_EDGE_KEYS and ev is not None}
            for e in v.get("outEdges", [])
        ]
    elif vtype == "INTEGER":
        if "min" in clean:
            clean["min"] = max(-2147483648, min(2147483647, int(clean["min"])))
        if "max" in clean:
            clean["max"] = max(-2147483648, min(2147483647, int(clean["max"])))
    elif vtype == "FOREIGN" and "importedVertex" in clean:
        clean["importedVertex"] = sanitize_vertex(clean["importedVertex"])
    return clean


OPEN_STRING_EDGE_NAMES = {
    "object-handle",
    "action-handle",
    "desired-property-achieved",
    "desired-property-unachieved",
    "dont-copy-object-attribute",
    "copy-relation",
}


def widen_for_task_project(dm: dict) -> dict:
    """Generalize Thor-specific closed ENUMERATIONs in library-datamap.json for arbitrary WorldSpec tasks."""
    vmap: dict[str, dict] = {v["id"]: v for v in dm["vertices"]}
    root = vmap.get(dm["rootId"])
    if not root or root.get("type") != "SOAR_ID":
        return dm

    def _to_string(vid: str) -> None:
        v = vmap.get(vid)
        if v and v.get("type") == "ENUMERATION":
            v.clear()
            v["id"] = vid
            v["type"] = "STRING"

    def _ensure_edge(parent_id: str, attr: str, target_id: str) -> None:
        pv = vmap.get(parent_id)
        if pv and pv.get("type") == "SOAR_ID":
            edges = pv.setdefault("outEdges", [])
            if not any(e.get("name") == attr and e.get("toId") == target_id for e in edges):
                edges.append({"name": attr, "toId": target_id})

    def _ensure_child_vertex(parent_id: str, attr: str, new_id: str, vdef: dict) -> str:
        pv = vmap.get(parent_id)
        if pv and pv.get("type") == "SOAR_ID":
            for e in pv.get("outEdges", []):
                if e.get("name") == attr and e["toId"] in vmap:
                    return e["toId"]
        if new_id not in vmap:
            vmap[new_id] = dict(vdef, id=new_id)
            dm["vertices"].append(vmap[new_id])
        _ensure_edge(parent_id, attr, new_id)
        return new_id

    # 1. Widen open-ended task identifier/declaration edges from closed Thor ENUMERATIONs to STRING
    for v in list(vmap.values()):
        if v.get("type") != "SOAR_ID":
            continue
        for e in v.get("outEdges", []):
            ename = e.get("name", "")
            if ename in OPEN_STRING_EDGE_NAMES:
                _to_string(e["toId"])
            elif ename in ("operator", "environment-output-map"):
                tv = vmap.get(e["toId"])
                if tv and tv.get("type") == "SOAR_ID":
                    for sub_e in tv.get("outEdges", []):
                        if ename == "environment-output-map" or sub_e.get("name") == "name":
                            _to_string(sub_e["toId"])

    # 2. Add standard WorldSpec `^ancestor-world` (repeatControl) and `^goal-met` vertices
    world_ids = [e["toId"] for e in root.get("outEdges", []) if e.get("name") == "world" and vmap.get(e["toId"], {}).get("type") == "SOAR_ID"]
    if world_ids:
        wid = world_ids[0]
        _ensure_edge(dm["rootId"], "ancestor-world", wid)
        for e in root.get("outEdges", []):
            if e.get("name") == "superstate" and vmap.get(e["toId"], {}).get("type") == "SOAR_ID":
                _ensure_edge(e["toId"], "ancestor-world", wid)
        objs_ids = [e["toId"] for e in vmap[wid].get("outEdges", []) if e.get("name") == "objects" and vmap.get(e["toId"], {}).get("type") == "SOAR_ID"]
        if objs_ids:
            task_vid = _ensure_child_vertex(objs_ids[0], "task", "worldspec0000000000000000000task", {"type": "SOAR_ID", "outEdges": []})
            _ensure_child_vertex(task_vid, "object-handle", "worldspec0000000000000000taskhdl", {"type": "STRING"})
            _ensure_child_vertex(task_vid, "anchored", "worldspec000000000000000taskanch", {"type": "ENUMERATION", "choices": ["true", "false"]})
            _ensure_child_vertex(task_vid, "type", "worldspec000000000000000tasktype", {"type": "STRING"})
            _ensure_child_vertex(task_vid, "goal-met", "worldspec000000000000000taskgoal", {"type": "ENUMERATION", "choices": ["true", "false"]})

    for e in root.get("outEdges", []):
        if e.get("name") == "desireds" and vmap.get(e["toId"], {}).get("type") == "SOAR_ID":
            for de in vmap[e["toId"]].get("outEdges", []):
                if de.get("name") == "desired" and vmap.get(de["toId"], {}).get("type") == "SOAR_ID":
                    for oe in vmap[de["toId"]].get("outEdges", []):
                        if oe.get("name") == "object" and vmap.get(oe["toId"], {}).get("type") == "SOAR_ID":
                            _ensure_child_vertex(oe["toId"], "goal-met", "worldspec0000000000000000desgoal", {"type": "ENUMERATION", "choices": ["true", "false"]})
                            _ensure_child_vertex(oe["toId"], "goal-part", "worldspec0000000000000000despart", {"type": "ENUMERATION", "choices": ["true", "false"]})

    return dm


def load_base_datamap() -> dict:
    if LIB_DM.is_file():
        raw = json.loads(LIB_DM.read_text(encoding="utf-8"))
        return widen_for_task_project({
            "rootId": raw["rootId"],
            "vertices": [sanitize_vertex(v) for v in raw.get("vertices", [])],
        })
    return {
        "rootId": "0000000000000000000000000000001",
        "vertices": [{"id": "0000000000000000000000000000001", "type": "SOAR_ID", "outEdges": []}],
    }


def ordered_top_files(inner_dir: Path, name: str) -> list[str]:
    """Order top-level `.soar` files in `inner_dir` cleanly while keeping any hand-added `.soar` files."""
    present = {p.name for p in inner_dir.glob("*.soar") if p.name != f"{name}_source.soar"}
    ordered: list[str] = []
    for fixed in ("_firstload.soar", "_readme.soar", f"{name}-rules.soar", "input.soar", "output.soar"):
        if fixed in present:
            ordered.append(fixed)
            present.remove(fixed)
    for normal in sorted(f for f in list(present) if not f.startswith("_escape-")):
        ordered.append(normal)
        present.remove(normal)
    for esc in sorted(present):
        ordered.append(esc)
    return ordered


def sync_vsa_project(name: str, rules_src: Path | None = None) -> Path:
    subproj_root = AGENT_DIR / name
    inner_dir = subproj_root / name
    inner_dir.mkdir(parents=True, exist_ok=True)

    rule_filename = f"{name}-rules.soar"
    dest_rules = inner_dir / rule_filename
    if rules_src is not None and rules_src.resolve() != dest_rules.resolve():
        shutil.copy2(rules_src, dest_rules)

    top_files = ordered_top_files(inner_dir, name)

    # Preserve existing subfolder `_source.soar` invocations (e.g. `elaborations/`, `all/`, high-level operators)
    sub_sources: list[str] = []
    for sub in sorted(p for p in inner_dir.iterdir() if p.is_dir()):
        sub_src = sub / f"{sub.name}_source.soar"
        if sub_src.is_file():
            sub_sources.append(f"pushd {sub.name}\nsource {sub.name}_source.soar\npopd")

    source_entries: list[str] = []
    for fn in top_files:
        if fn in ("_firstload.soar", "_readme.soar"):
            source_entries.append(f"source {fn}")
    source_entries.extend(sub_sources)
    for fn in top_files:
        if fn not in ("_firstload.soar", "_readme.soar"):
            source_entries.append(f"source {fn}")

    (inner_dir / f"{name}_source.soar").write_text(
        "\n".join(source_entries) + ("\n" if source_entries else ""),
        encoding="utf-8",
    )
    (subproj_root / f"{name}.soar").write_text(f"pushd {name}\nsource {name}_source.soar\npopd\n", encoding="utf-8")

    vsa_path = subproj_root / f"{name}.vsa.json"
    if vsa_path.is_file():
        vsa = json.loads(vsa_path.read_text(encoding="utf-8"))
        dm = widen_for_task_project({
            "rootId": vsa["datamap"]["rootId"],
            "vertices": [sanitize_vertex(v) for v in vsa["datamap"].get("vertices", [])],
        })
        existing_children: list[dict] = list(vsa.get("layout", {}).get("children", []))
    else:
        dm = load_base_datamap()
        existing_children = []

    # Keep all existing VisualSoar/MCP layout nodes (folders, operators, etc.) whose backing file/folder still exists,
    # and append `FILE_OPERATOR` nodes for any newly created top-level `.soar` files not yet in layout.
    kept_children: list[dict] = []
    represented_files: set[str] = set()
    for child in existing_children:
        if not isinstance(child, dict):
            continue
        cfile = child.get("file")
        cfolder = child.get("folder")
        if cfolder and (inner_dir / cfolder).is_dir():
            kept_children.append(child)
            if cfile:
                represented_files.add(cfile)
        elif cfile and (inner_dir / cfile).is_file():
            kept_children.append(child)
            represented_files.add(cfile)

    for fn in top_files:
        if fn not in represented_files:
            stem = fn[:-5] if fn.endswith(".soar") else fn
            kept_children.append({
                "type": "FILE_OPERATOR",
                "id": f"file-{stem}",
                "name": stem,
                "file": fn,
            })

    vsa_out = {
        "version": "6",
        "datamap": dm,
        "layout": {
            "type": "OPERATOR_ROOT",
            "id": "root",
            "name": name,
            "folder": name,
            "children": kept_children,
        },
    }
    vsa_path.write_text(json.dumps(vsa_out, indent=2) + "\n", encoding="utf-8")

    load_agent = AGENT_DIR / "load-agent.soar"
    if load_agent.is_file():
        load_txt = load_agent.read_text(encoding="utf-8")
        block = f"pushd {name}\nsource {name}.soar\npopd\n"
        if f"source {name}.soar" not in load_txt:
            load_agent.write_text(load_txt.rstrip() + "\n\n" + block, encoding="utf-8")

    return vsa_path


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print(__doc__.strip(), file=sys.stderr)
        return 1
    name = sys.argv[1].strip()
    rules_src = Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else None
    vsa_path = sync_vsa_project(name, rules_src)
    print(f"[vsa] Synced VisualSoar v6 project: {vsa_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
