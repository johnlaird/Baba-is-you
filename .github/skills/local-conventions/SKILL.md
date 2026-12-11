---
name: local-conventions
description: Define task-specific (`project-only`) conventions or incubate general (`candidate-upstream`) conventions in `conventions/LOCAL-CONVENTIONS.md` without polluting shared infrastructure repositories.
---

# Local Conventions (`/local-conventions`)

Shared `conventions` holds architecture- and world-general conventions. Domain-specific rules (e.g., simulator affordance derivations, custom game perception conventions) and experimental convention ideas live in `conventions/LOCAL-CONVENTIONS.md` inside this project repository.

## 1. Choose the Right Table in `conventions/LOCAL-CONVENTIONS.md`
- **`project-only` (`LC-001`, `LC-002`, ...):** Task- or environment-specific conventions that apply permanently to this project alone.
- **`candidate-upstream` (`CU-001`, `CU-002`, ...):** Domain-general conventions being tested locally before opening a pull request to `conventions`. `scripts/check.py` lists active `candidate-upstream` rows under `[ENTAILED UPSTREAM WORK]` so they are remembered when ready to upstream.

## 2. Testing Local Edits to Shared `conventions` / `competencies` / `agentgen`
When iterating on an upstream convention or library change across sibling checkouts on disk without pushing to GitHub:
```bash
python3 scripts/initialize.py --local-dep conventions=../conventions --local-dep competencies=../competencies
```
- Local `python3 scripts/check.py` passes (`exit 0`) and stamps `PROVENANCE.md` with `WARNING: LOCAL-DEV-OVERRIDE`.
- Before releasing or merging to `main`, restore pinned releases with `python3 scripts/initialize.py --clear-local-deps`.
