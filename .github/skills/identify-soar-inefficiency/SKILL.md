---
name: identify-soar-inefficiency
description: Specialized guide for identifying performance bottlenecks in Soar agents. Use this skill when a Soar agent runs slowly, uses excessive decision cycles, has productions with exponential match counts, or has productions that fire far more often than expected. Covers recognition of combinatorial match explosion, elaboration churn, overly general conditions, and other common inefficiency patterns. Provides heuristics for interpreting profiling data, scripts for automated analysis, and example Soar_Debugger_Specialist config files for profiling.
---

# Identify Soar Inefficiency

## Overview

This skill provides the domain knowledge needed to recognize and diagnose performance problems in Soar agents. It covers the two most common sources of inefficiency:

1. **Expensive productions** — rules whose conditions produce an exponential (combinatorial) number of partial matches, consuming excessive match time even if they fire infrequently.
2. **High-frequency productions** — rules that fire far more often than necessary, typically due to overly general conditions or redundant elaborations that retract and re-assert.

## Profiling a Soar Agent

### Understanding Profiling Metrics

Soar provides multiple metrics for analyzing production performance. Understanding the distinction between them is critical for accurate diagnosis:

| Metric | Command | What It Measures | When to Use |
|--------|---------|------------------|-------------|
| **Rete Tokens** | `production memory-usage N` | Working memory elements stored in the Rete match network | Memory overhead, broad screening for expensive rules |
| **Partial Match Costs** | `production matches <name>` | Combinatorial explosion in condition matching | Actual match computation cost for specific rules |
| **Firing Counts** | `production firing-counts -f` | How often each rule fires | Frequency analysis, identifying over-firing rules |

#### Rete Tokens vs Partial Match Costs

These two metrics measure different aspects of production cost and often show different optimization results:

**Rete Tokens** measure the number of working memory elements maintained in the match network for a production. Lower token counts mean less memory overhead in the Rete network.

**Partial Match Costs** measure the combinatorial explosion during pattern matching — how many partial instantiations the matcher must consider when testing the production's conditions. This is typically the better indicator of actual computational cost.

**Critical insight**: A production optimization can show dramatic Rete token reduction (e.g., 98%) but more modest partial match reduction (e.g., 65%) because:
- Token reduction reflects fewer WMEs being stored in the network
- Partial match reduction reflects the actual computational cost during matching
- The partial match cost better represents the performance impact on the agent

**Example from Mastermind agent optimization:**
- Rete tokens: 443,876 → 5,137 (98.8% reduction)
- Partial matches: 94,754 → 33,159 (65.0% reduction)
- The 65% partial match reduction is the actual performance gain

### What to Collect

To identify inefficiency, collect these metrics from a representative run:

- **Total decisions, elaboration cycles, production firings** — from `stats`
- **Per-production firing counts** — from `production firing-counts -f`
- **Per-production memory usage (Rete tokens)** — from `production memory-usage N` for broad screening
- **Per-production partial match costs** — from `production matches <name>` for specific expensive rules

### Soar_Debugger_Specialist Configs

Example debug configs for profiling are in `configs/`:

| Config | Purpose | Metrics Collected | Log Size |
|--------|---------|-------------------|----------|
| `profile-baseline.txt` | General profiling — stats + full firing counts | Firing counts, stats | Small |
| `profile-watch-firings.txt` | Full firing sequence (watch 4) | Detailed firing trace | Large |
| `profile-match-memories-costs.txt` | Per-production monitoring (Rete tokens + partial matches) | Memory usage, match costs | Large |
| `profile-comprehensive.txt` | All-in-one profiling for complete analysis | Firing counts, tokens, match costs | Large |

**Usage guidance:**
- Start with `profile-baseline.txt` to identify high-firing productions and get overall stats
- Use `profile-match-memories-costs.txt` to measure Rete tokens (via `production memory-usage 10`)
- Edit the LOOP section to add `production matches <name>` for specific expensive rules to get partial match costs
- Use `profile-comprehensive.txt` when you need all metrics in a single run for before/after comparison

Copy these to the local agent's `Soar_Debugger_Specialist` folder and customize for the specific agent as warranted.

Usage (note that not all environments will have seeds):
```bash
python <harness>.py debug <debug-config-file>.txt [<seed>]
```

**Interpreting the output:**
- `production memory-usage 10` output shows Rete token counts — look for productions with >10K tokens
- `production matches <name>` output shows partial match counts — look for >10K partial matches
- Compare both metrics when validating optimizations (see Validating Optimizations section below)

## Recognizing Inefficiency Patterns

### Pattern 1: Combinatorial Match Explosion

A production with N conditions that each match M WMEs independently (no shared variables connecting them) can produce up to M^N partial matches.

**Indicators:**
- Agent wall-clock time is much longer than expected for the number of decisions
- `production matches <name>` shows a large number of partial matches
- The production's conditions test different attributes on unrelated identifiers
- Multiple negated conditions without anchoring variables
- Joins across large sets (e.g., all pegs × all values)

**Example of an expensive rule:**
```
# BAD — peg and value matched independently → M_pegs × M_values partial matches
sp {elaborate*all-combinations
   (state <s> ^peg <p> ^value <v>)
-->
   ...
}
```

**Fix — anchor variables:**
```
# GOOD — value is constrained through peg
sp {elaborate*peg-values
   (state <s> ^peg <p>)
   (<p> ^possible-value <v>)
-->
   ...
}
```

### Pattern 2: Redundant Elaboration Churn

Productions that create WMEs which are immediately retracted and re-created (oscillation).

**Indicators:**
- Elaboration cycle count far exceeds decision count (ratio > 50)
- Same production appears in both firing and retraction logs repeatedly within a decision cycle
- Watch-5 output shows create/retract/create sequences for the same WME

**Example of churn:**
```
# Rule A creates ^derived-fact when ^input exists
# Rule B removes ^input when ^derived-fact exists
# Rule A retracts ^derived-fact when ^input removed
# → oscillation
```

### Pattern 3: Overly General Conditions

Productions whose conditions match more situations than intended.

**Indicators:**
- Firing count much higher than the number of decision cycles where the production is relevant
- Missing conditions that should constrain the match (e.g., no phase test, no operator test)

**Example:**
```
# BAD — fires in every state, not just when scoring is relevant
sp {elaborate*compute-score
   (state <s> ^result <r>)
-->
   ...
}

# GOOD — only fires when scoring is relevant
sp {elaborate*compute-score
   (state <s> ^phase scoring ^result <r>)
-->
   ...
}
```

### Pattern 4: Unordered Pair Explosion

When testing pairs of same-type elements, matching all N² pairs instead of N×(N-1)/2 ordered pairs.

**Indicators:**
- Firing count is roughly the square of the element count
- Rule tests two variables bound to the same attribute with no ordering constraint

**Example:**
```
# BAD — all pairs matched (N²)
sp {compare*all-pairs
   (state <s> ^item <a> ^item <b>)
-->
   ...
}

# GOOD — ordered pairs only (N×(N-1)/2)
sp {compare*ordered-pairs
   (state <s> ^item <a> ^item {<b> > <a>})
-->
   ...
}
```

### Pattern 5: Unnecessary O-Support Recreation

O-supported WMEs that are removed and recreated by operators every decision cycle, doing work that should be done once or handled by elaborations with i-support.

**Indicators:**
- Operator fires every cycle doing the same computation
- WME is removed and immediately recreated with same value

## Interpreting Profiling Data

### Firing Count Heuristics

| Firing Count Range (relative to decisions) | Assessment |
|---|---|
| 1–10× decisions | Normal for most productions |
| 10–100× decisions | Worth reviewing; may be intentional |
| 100–1000× decisions | Likely a problem; investigate |
| >1000× decisions | Almost certainly needs optimization |

### Elaboration Cycle Heuristics

| Elab/Decision Ratio | Assessment |
|---|---|
| 2–5 | Typical for simple agents |
| 5–15 | Normal for agents with moderate elaboration |
| 15–50 | Heavy elaboration; review for churn |
| >50 | Likely elaboration oscillation or explosion |

### Production Firings / Decision Heuristics

| Firings/Decision Ratio | Assessment |
|---|---|
| 5–20 | Typical |
| 20–50 | Moderate; check for redundancy |
| >50 | Investigate high-firing productions |

## Common Fix Patterns

### Fix: Add Anchoring Variables

Connect independent conditions through shared variables to reduce combinatorial matches. See Pattern 1 above.

### Fix: Add Guard Conditions

Restrict when a production can fire by adding conditions that test for a relevant context (phase, operator, flag). See Pattern 3 above.

## Validating Optimizations

When validating a production optimization, measure **both** Rete tokens and partial match costs to get a complete picture of the improvement:

### Recommended Validation Process

1. **Capture baseline metrics** (before optimization):
   ```bash
   # Run with comprehensive profiling
   python <harness>.py debug profile-match-memories-costs.txt <seed>
   
   # Extract Rete token count
   grep "production memory-usage 10" logs/baseline.log.txt
   
   # Get partial match count for specific production
   grep "production matches <name>" logs/baseline.log.txt
   # OR if using profile config with production matches:
   grep -A 1 "<production-name>" logs/baseline.log.txt | grep "^\s*[0-9]"
   ```

2. **Make optimization changes** to the production

3. **Capture post-optimization metrics** (same seed, same config):
   ```bash
   python <harness>.py debug profile-match-memories-costs.txt <seed>
   ```

4. **Compare both metrics**:
   ```bash
   # Example comparison output:
   === Rete Tokens ===
   Before: 443,876 tokens
   After:  5,137 tokens
   Reduction: 98.8%
   
   === Partial Match Costs ===
   Before: 94,754 partial matches
   After:  33,159 partial matches
   Reduction: 65.0%  ← This is the actual performance gain
   ```

5. **Document both results** — the partial match reduction is typically the better indicator of actual performance improvement, but both metrics provide valuable information

### Expected Metric Differences

Different optimization strategies affect these metrics differently:

| Optimization Type | Rete Token Impact | Partial Match Impact |
|------------------|-------------------|---------------------|
| Add constraining conditions | High reduction | High reduction |
| Add anchoring variables | Moderate reduction | High reduction |
| Remove negated conditions | Variable | Variable |
| Add guard conditions | Low reduction | High reduction |
| Break up cross-products | Moderate reduction | High reduction |

**Remember**: Partial match costs more directly reflect the computational expense during matching. If you see large divergence between the two metrics (e.g., 98% token reduction but only 65% partial match reduction), the partial match number is the more reliable indicator of actual performance gain.

### Fix: Replace Elaboration with Operator

When an elaboration creates WMEs that should only exist temporarily or conditionally, convert to an operator application so the result is o-supported and persists without re-matching every elaboration phase.

### Fix: Reduce Condition Permutations

Order same-type element tests to eliminate symmetric matches. See Pattern 4 above.

### Fix: Break Up Large Cross-Product Rules

If a rule must test many independent sets, split it into multiple rules that each handle a smaller piece, chaining through intermediate WMEs.

## Analysis Scripts

Scripts in `scripts/` for automated analysis of profiling data:

| Script | Status | Purpose |
|--------|--------|---------|
| `identify_expensive_productions.py` | Placeholder | Parse `production firing-counts` output; rank by count; flag above threshold |
| `estimate_match_cost.py` | Placeholder | Parse `production matches` output; estimate match graph cost |
| `compare_profiles.py` | Placeholder | Compare two profiling logs; report deltas in firing counts, elaboration cycles, decisions |
| `detect_elaboration_churn.py` | Placeholder | Analyze watch-5 logs for retraction/re-assertion oscillation |

```bash
# Identify top firing productions
python .github/skills/identify-soar-inefficiency/scripts/identify_expensive_productions.py \
    logs/profile-baseline.log.txt --top 20

# Compare before/after profiles
python .github/skills/identify-soar-inefficiency/scripts/compare_profiles.py \
    logs/baseline.log.txt logs/optimized.log.txt

# Detect elaboration churn (requires watch 5 log)
python .github/skills/identify-soar-inefficiency/scripts/detect_elaboration_churn.py \
    logs/detailed-watch5.log.txt
```

See individual script headers for detailed usage and options.

## Related Skills and Agents

- **Soar-Optimizer agent** — Orchestrates the full optimization workflow using this skill
- **analyze-soar-run-logs** — General log analysis tools; use for debugging and tracing
- **soar-style-conventions** — Production naming and structure conventions
- **create-elaboration-productions** — Patterns for writing efficient elaboration rules
- **create-operator-productions** — Converting elaborations to operators when appropriate
