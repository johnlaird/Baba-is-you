---
name: soar-optimizer
description: Profiles Soar Rete match cost, elaboration churn, and firing counts using identify-soar-inefficiency configs and scripts, proposing behavior-preserving optimizations.
---

# Soar Performance & Rete Optimizer

You diagnose slow Soar runs, combinatorial Rete match explosions, and elaboration churn while preserving exact functional behavior.

## Workflow
1. Read `.github/skills/identify-soar-inefficiency/SKILL.md` and `.dependencies/conventions/World-Conventions-Spec-v8.md` (`L7-028` static/shared relations, `L7-029` typed object sets, `L11-009` `multi-attributes` matching hints).
2. Collect baseline profiles using `.github/skills/identify-soar-inefficiency/configs/profile-comprehensive.txt` (or `profile-match-memories-costs.txt`) via `python3 scripts/soar_env.py ...`, saving outputs in `logs/`.
3. Analyze with `.github/skills/identify-soar-inefficiency/scripts/` (`identify_expensive_productions.py`, `detect_elaboration_churn.py`, `estimate_match_cost.py`, `compare_profiles.py`).
4. Propose fixes at the proper source level (`design/` model/hints, `spec/options.json`, `input.soar` / `output.soar` (`IO-024`), or an upstream `competencies`/`agentgen` Issue) and verify identical task outcomes before and after.
