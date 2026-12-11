# Local Conventions (`LOCAL-CONVENTIONS.md`)

Use this file to record conventions scoped to this task agent project alongside the shared conventions in `.dependencies/conventions/` (see `.claude/skills/local-conventions/SKILL.md`).

---

## 1. `project-only` Conventions (Domain / Task-Specific)

Conventions specific to this agent's domain, environment, or representation that belong permanently in this repository rather than in shared `conventions`.

| ID | Area | Convention | Rationale |
|---|---|---|---|
| BB-1 | World model | The internal world never creates or deletes objects: a destroyed object gets `gone true`, and a transform changes `kind` in place. `input.soar` matches environment `^id`s to world objects (spec C-10, A-7) | WorldSpec universal conditions expand over the initial objects (spec G-3) |
| BB-2 | Rules | Game rules and properties are derived in every world from word positions, never copied from `^io` (spec C-4, C-5) | Look-ahead must see rules change when words move; `^io ^rule` is only a check (T-6) |

---

## 2. `candidate-upstream` Conventions (Incubating for Shared `conventions` PR)

General conventions discovered while building this agent that are candidates for an upstream pull request to `conventions`. Rows in this table are surfaced by `python3 scripts/check.py` under `[ENTAILED UPSTREAM WORK]` until promoted upstream and retired here.

| ID | Target Upstream Level | Proposed Convention | Entailed Checker / Generator / Library Work |
|---|---|---|---|
| _none_ | ? | ? | ? |
