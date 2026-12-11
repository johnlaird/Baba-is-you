---
name: github-workflow
description: Create a dedicated GitHub repository for a new task agent from `soar-agent-template`, work on topic branches, checkpoint locally, and open Draft PRs cleanly.
---

# Git & GitHub Workflow for Task Agent Projects

## 1. Create a Dedicated Repository for Each Task Agent
Each task agent (`RouteFollower`, `NetHack`, a puzzle agent, etc.) lives in its own standalone repository -- never push task work back to `soar-agent-template` (`scripts/initialize.py` automatically locks pushes if `origin` still points at `soar-agent-template`).

- **Starting a brand-new task repo on GitHub:**
  ```bash
  gh repo create <owner>/<task>-soar --template scijones/soar-agent-template --private --clone
  cd <task>-soar
  python3 scripts/initialize.py
  ```
- **Re-pointing an existing local copy of the template to its own repo:**
  ```bash
  gh repo create <owner>/<task>-soar --private --source=. --remote=origin
  ```

## 2. Work on Topic Branches (`<initials>/<topic>`)
`.git/hooks/pre-push` blocks accidental direct pushes to `main` and blocks `>1 MB` `.zip` archives.
```bash
git switch -c <initials>/<topic>
git add -A && git commit -m "<checkpoint summary>"
```

## 3. Push Branches & Open Draft PRs When Ready
- Save cloud backups without sending review notifications or burning CI minutes on WIP checkpoints:
  ```bash
  git push -u origin HEAD
  gh pr create --draft --title "<summary>" --body "<verification summary>"
  ```
  *(Run `python3 scripts/check.py` locally while iterating; Draft PRs skip hosted runners until `gh pr ready`, or run `gh workflow run ci.yml --ref <branch>` on demand.)*
- When `python3 scripts/check.py` passes and the branch is ready to merge:
  ```bash
  gh pr ready
  gh pr merge --merge --delete-branch
  ```
