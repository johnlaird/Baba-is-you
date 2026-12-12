#!/usr/bin/env python3
"""Declare the BaBa task's working-memory structure in agent/baba/baba.vsa.json through the Soar MCP server.

    python scripts/datamap_task.py            # add whatever is missing (idempotent)

The edits go through the `soar` MCP server's own tools (datamap_get_tree, datamap_create_attribute_vertex,
datamap_create_linked_attribute_edge), driven over stdio as Claude Code drives them, so the .vsa.json stays in
the form VisualSoar and soar-code-extension write. The structure declared is the one the generated rules
(design/baba-spec.py), input.soar, output.soar and the _escape-*.soar files use.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VSA = str((ROOT / "agent" / "baba" / "baba.vsa.json").resolve())

E = "ENUMERATION"
S = "STRING"
I = "INTEGER"
ID = "SOAR_ID"

ITEM_KINDS = ["bot", "wall", "rock", "flag", "water", "lava", "skull", "key", "tile", "gem", "text"]
WORDS = ITEM_KINDS[:-1] + ["text", "is", "and", "you", "win", "stop", "push", "defeat", "sink", "hot", "melt", "move", "none"]
DIRS = ["up", "down", "left", "right"]

# (attribute, type, enum choices or None, children) -- children are declared under a SOAR_ID
OBJECT_PROPS = [
    ("object-handle", S, None, []), ("anchored", E, ["true"], []), ("name", S, None, []),
    ("type", E, ["cell", "item", "direction", "turn", "task"], []),
    ("static", E, ["true"], []), ("x", I, None, []), ("y", I, None, []),
    ("kind", E, ITEM_KINDS, []), ("dir", E, DIRS, []), ("gone", E, ["no", "yes"], []),
    ("heading", E, DIRS, []), ("opposite", E, DIRS, []), ("phase", E, ["building", "player", "shift", "settle"], []),
    ("fixed", ID, None, [("word", E, WORDS, []), ("wclass", E, ["noun", "is", "and", "property", "thing"], []),
                         ("complement", E, ["no", "yes"], []), ("solid", E, ["no", "yes"], [])]),
]
RELATIONS = ["at", "next", "pattern", "rule", "prop-of", "stopper-at", "pushcell", "open", "transforms",
             "mover-blocked", "lost"]
PERCEPT_OBJECT = [("id", I, None, []), ("kind", E, ITEM_KINDS, []), ("word", E, WORDS, []), ("x", I, None, []),
                  ("y", I, None, []), ("dir", E, DIRS, [])]
STATE = [
    ("percept", ID, None, [("level", S, None, []), ("width", I, None, []), ("height", I, None, []),
                           ("turn", I, None, []), ("status", E, ["playing", "won", "no-you"], []),
                           ("gameover", E, ["false", "true"], []), ("object", ID, None, PERCEPT_OBJECT)]),
    ("word-info", ID, None, [("entry", ID, None, [("word", E, WORDS, []), ("wclass", E, ["noun", "is", "and", "property"], []),
                                                  ("complement", E, ["no", "yes"], []), ("solid", E, ["no", "yes"], [])])]),
    ("int", ID, None, [("value", I, None, []), ("succ", ID, None, [("value", I, None, [])])]),
    ("world-built", E, ["cells", "linked"], []),
]
IO_INPUT = [
    ("game", ID, None, [("name", E, ["baba"], []), ("level", S, None, []), ("width", I, None, []), ("height", I, None, [])]),
    ("observation", ID, None, [("turn", I, None, []), ("status", E, ["playing", "won", "no-you"], []),
                               ("last-action", S, None, []), ("last-move-status", E, ["complete", "failed", "none"], []),
                               ("object", ID, None, PERCEPT_OBJECT + [("property", S, None, [])])]),
    ("gameover", E, ["false", "true"], []),
]
# resolve and settle appear in the generated environment-effect rules, which never match (G-6)
IO_OUTPUT = [("command", ID, None, [("action", E, DIRS + ["idle", "wait", "undo", "restart", "resolve", "settle"], []),
                                    ("status", E, ["complete", "failed", "error"], []),
                                    ("effect-applied", E, ["true"], [])])]


class MCP:
    def __init__(self):
        self.p = subprocess.Popen(["node", str(ROOT / "scripts" / "mcp_proxy.js")], cwd=ROOT, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True, encoding="utf-8")
        self.n = 0
        self.call_raw("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                     "clientInfo": {"name": "datamap_task", "version": "1"}})
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.p.stdin.flush()

    def call_raw(self, method, params):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}) + "\n")
        self.p.stdin.flush()
        while True:
            msg = json.loads(self.p.stdout.readline())
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    def tool(self, name, **args):
        r = self.call_raw("tools/call", {"name": name, "arguments": dict(projectFile=VSA, **args)})
        payload = json.loads(r["content"][0]["text"])
        if r.get("isError") or not payload.get("ok"):
            raise RuntimeError(f"{name} {args}: {payload}")
        return payload["result"]

    def children(self, vid):
        t = self.tool("datamap_get_tree", rootVertexId=vid, maxDepth=1)["root"]
        return {a["name"]: a["targetId"] for a in t.get("attributes", [])}

    def ensure(self, parent, attr, typ, choices=None, comment="BaBa task (scripts/datamap_task.py)"):
        have = self.children(parent)
        if attr in have:
            if choices:   # an enumeration declared earlier gets the current choices
                self.tool("datamap_update_attribute_edge", parentVertexId=parent, attributeName=attr, enumChoices=choices)
            return have[attr], False
        args = dict(parentVertexId=parent, attributeName=attr, type=typ, comment=comment)
        if choices:
            args["enumChoices"] = choices
        r = self.tool("datamap_create_attribute_vertex", **args)
        vid = r.get("targetVertexId") or r.get("vertexId") or r.get("createdVertexId") or self.children(parent)[attr]
        return vid, True

    def ensure_tree(self, parent, spec):
        added = 0
        for attr, typ, choices, kids in spec:
            vid, new = self.ensure(parent, attr, typ, choices)
            added += new
            if kids:
                added += self.ensure_tree(vid, kids)
        return added

    def link(self, parent, attr, target):
        have = self.children(parent)
        if attr in have:
            return 0
        self.tool("datamap_create_linked_attribute_edge", parentVertexId=parent, attributeName=attr, targetVertexId=target)
        return 1


def main() -> int:
    m = MCP()
    root = m.tool("datamap_get_tree", maxDepth=1)["rootVertexId"]
    top = m.children(root)
    added = m.ensure_tree(root, STATE)
    # the world: object types under ^objects (each an object vertex), and the relations with their arguments
    world = top["world"]
    objects = m.children(world)["objects"]
    # the search estimate (G-9, _escape-search-heuristic.soar)
    added += m.ensure_tree(world, [("you-win-distance", I, None, []), ("estimated-remaining-cost", I, None, [])])
    obj_vertex, new = m.ensure(objects, "item", ID)
    added += new + m.ensure_tree(obj_vertex, OBJECT_PROPS)
    for t in ("cell", "direction", "turn", "task"):
        added += m.link(objects, t, obj_vertex)
    rel_vertex, new = m.ensure(world, "at", ID)
    added += new
    for k in range(1, 6):   # a relation's arguments are world objects
        added += m.link(rel_vertex, f"argument{k}", obj_vertex)
    for r in RELATIONS[1:]:
        added += m.link(world, r, rel_vertex)
    # the problem space's relation declarations, and the output map's internal entries (G-6)
    ps = top["problem-space"]
    added += m.ensure_tree(ps, [("copy-relation", S, None, []), ("share-relation", S, None, [])])
    eom = top["environment-output-map"]
    added += m.ensure_tree(eom, [("action", ID, None, [("action-handle", S, None, [])])])
    # ^io
    io = m.children(top["io"])
    added += m.ensure_tree(io["input-link"], IO_INPUT)
    added += m.ensure_tree(io["output-link"], IO_OUTPUT)
    integ = m.tool("datamap_check_integrity")
    print(f"datamap: {added} attribute(s) added; integrity: {json.dumps(integ)[:300]}")
    m.p.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
