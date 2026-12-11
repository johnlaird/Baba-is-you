---
name: analyze-soar-run-logs
description: Tools for analyzing Soar execution log files. Use this skill when examining Soar run logs to extract patterns, diagnose issues, track production firings, monitor operator selection, analyze decision cycles, or compare execution traces. Provides scripts and patterns for systematic log analysis during debugging and validation.
license: Proprietary. LICENSE.txt has complete terms
---

# Analyze Soar Run Logs

## Overview

This skill provides tools and patterns for analyzing Soar execution log files generated during agent runs. Log analysis is essential for debugging issues, validating refactoring changes, understanding agent behavior, and identifying performance bottlenecks (for optimization).

## When to Use This Skill

Use this skill when you need to:

- **Debug unexpected behavior** - Trace decision cycles where agent behavior diverges from expected
- **Validate refactoring** - Compare logs before/after refactoring to ensure identical behavior
- **Identify performance issues** - Find production firing bottlenecks or excessive elaboration cycles
- **Understand operator selection** - Trace why specific operators were/weren't selected
- **Track WME changes** - Monitor creation/removal of specific working memory elements
- **Compare execution traces** - Diff logs from different runs or configurations
- **Extract metrics** - Count decision cycles, operator applications, production firings

## Log File Structure

Soar log files contain structured output controlled by watch levels and debug commands:

### Watch Level Output

- **Watch 0**: Minimal (startup/shutdown messages)
- **Watch 1**: Decision cycles and phases
- **Watch 2**: Operator selection details
- **Watch 3**: Working memory changes (WME additions/removals)
- **Watch 4**: Production firings
- **Watch 5**: Maximum detail (all of the above plus internal details)

### Common Log Patterns

```
Decision Cycle N
  Phase: input
  Phase: proposal
  Phase: decision
    Operator selected: O1
  Phase: application
  Phase: output
```

### Production Firing Format

```
Firing: production-name
  Matched: <bindings>
  Actions: <WME additions/modifications>
```

### WME Change Format

```
  => WME: (<id> ^attribute value)   # Addition
  <= WME: (<id> ^attribute value)   # Removal
```

## Analysis Scripts

The following scripts are available in the `scripts/` directory for automated log analysis:

### Available Scripts (Placeholders)

1. **`extract_decision_cycles.py`**
   - Extracts decision cycle boundaries and phase transitions
   - Outputs: CSV with cycle numbers, phases, timing

2. **`count_production_firings.py`**
   - Counts firing frequency for each production
   - Outputs: Sorted list of productions by firing count

3. **`trace_operator_selection.py`**
   - Tracks which operators were proposed and selected each cycle
   - Outputs: Timeline of operator selection decisions

4. **`find_wme_pattern.py`**
   - Searches for specific WME patterns across the log
   - Outputs: Decision cycles where pattern appears

5. **`compare_logs.py`**
   - Diffs two log files to identify behavioral differences
   - Outputs: First decision cycle where logs diverge

6. **`extract_impasses.py`**
   - Identifies impasse creation and resolution
   - Outputs: Impasse types, durations, resolutions

7. **`analyze_elaboration_cycles.py`**
   - Tracks elaboration phase performance
   - Outputs: Cycles with excessive elaborations, bottleneck productions

8. **`extract_production_matches.py`**
   - Parses `production matches` command output
   - Outputs: Why productions did/didn't fire

9. **`track_preference_changes.py`**
   - Monitors operator preference evolution
   - Outputs: Preference changes that affected selection

10. **`generate_execution_summary.py`**
    - Creates high-level summary of entire run
    - Outputs: Total cycles, operators used, production firings, final state

### Script Usage Pattern

```bash
# Generic usage pattern (will be implemented)
python3 .github/skills/analyze-soar-run-logs/scripts/<script-name>.py <logfile> [options]

# Example (future):
python3 .github/skills/analyze-soar-run-logs/scripts/count_production_firings.py \
    logs/run-2026-01-27.log.txt \
    --top 20 \
    --output firings.csv
```

## Manual Analysis Patterns

When scripts are unavailable or insufficient, use these manual patterns:

### Pattern 1: Find First Divergence Point

When comparing two logs to find where behavior differs:

1. **Search for decision cycle markers**: Look for "Decision Cycle N"
2. **Compare operator selections**: Check "Operator selected" lines
3. **Identify first mismatch**: Note the cycle number where they differ
4. **Examine state before divergence**: Look at WMEs created in previous cycles

### Pattern 2: Trace Production Firing

To understand why a production fired (or didn't fire):

1. **Locate target decision cycle**: Find "Decision Cycle N"
2. **Find production firing**: Search for "Firing: production-name"
3. **Examine bindings**: Check what variables matched
4. **Verify conditions**: Confirm all tested WMEs existed

### Pattern 3: Diagnose Missing WME

When expected WME doesn't appear:

1. **Search for creation pattern**: Look for `=> WME: (<id> ^attribute value)`
2. **If not found**: Check if production that should create it fired
3. **Check production matches**: Look for `production matches` output
4. **Verify conditions**: Ensure all conditions for that production were met

### Pattern 4: Identify Operator Selection Issue

When wrong operator is selected:

1. **Find decision phase**: Locate "Phase: decision" in target cycle
2. **Check proposed operators**: Look at "Phase: proposal" output
3. **Examine preferences**: Search for preference output before selection
4. **Trace preference rules**: Find which rules added better/worse/best preferences

### Pattern 5: Performance Analysis

To find production firing bottlenecks:

1. **Extract firing counts**: Look for "production firing-counts" output
2. **Identify high-frequency productions**: Productions firing hundreds of times
3. **Check elaboration cycles**: Cycles with many elaboration firings
4. **Locate infinite elaboration**: Multiple elaborations firing in same cycle repeatedly

## Common Analysis Tasks

### Task: Validate Refactoring

**Goal**: Ensure agent behavior is identical after refactoring

**Approach**:
1. Generate baseline log with seed: `python script.py debug baseline.txt 1234`
2. Apply refactoring changes
3. Generate post-refactoring log: `python script.py debug refactored.txt 1234`
4. Compare logs:
   - Check total decision cycles (should match)
   - Compare operator selection sequence
   - Verify same output commands issued
   - Confirm same final state reached

**Success Criteria**: Logs show identical operator sequences and final outcomes

### Task: Debug Missing Elaboration

**Goal**: Find why expected WME is not created

**Approach**:
1. Identify which production should create the WME
2. Search log for that production's firing
3. If not firing, create debug config with `production matches <name>`
4. Run with debug config to see why conditions aren't met
5. Trace back to find which prerequisite WME is missing

### Task: Debug Operator Selection

**Goal**: Understand why unexpected operator was selected

**Approach**:
1. Find decision cycle with wrong selection
2. Look at all proposed operators in that cycle
3. Check preference output (use `preferences <s> ^operator` in debug config)
4. Identify which preference rule caused selection
5. Examine why preference rule fired (or didn't fire for expected operator)

### Task: Identify Performance Bottleneck

**Goal**: Find productions causing excessive firings

**Approach**:
1. Run with `watch 4` to capture all firings
2. Extract `production firing-counts -f` from end of log
3. Identify productions with highest counts
4. Examine those productions for optimization opportunities:
   - Can conditions be more specific?
   - Are there duplicate elaborations?
   - Can expensive tests be moved to earlier conditions?

## Integration with Debug Configurations

Log analysis works best when combined with targeted debug configurations:

### Debug Config for Production Analysis

```
production-debug.log.txt
[INITIAL]
watch 4
pwatch --add-filter problematic*production*

[LOOP]
production matches problematic*production*pattern
run -e 1

[END]
production firing-counts -f
```

### Debug Config for Operator Tracking

```
operator-debug.log.txt
[INITIAL]
watch 3

[LOOP]
print --depth 1 <s> ^operator
preferences <s> ^operator
run -d 1

[END]
stats
```

### Debug Config for WME Monitoring

```
wme-debug.log.txt
[INITIAL]
watch 5

[LOOP]
print --depth 5 <s> ^target-attribute
run -e 1

[END]
print --depth 10 <s>
```

## Best Practices

1. **Use deterministic seeds** - Same seed produces same log for reliable comparison
2. **Create focused debug configs** - Don't try to capture everything; target specific issues
3. **Save and label logs** - Use descriptive names: `baseline-seed1234-2026-01-27.log`
4. **Compare incrementally** - When making changes, compare each iteration
5. **Automate where possible** - Use scripts for repetitive analysis tasks
6. **Document findings** - Keep issue log with relevant cycle numbers and observations
7. **Start broad, then narrow** - Use watch 3 first, then watch 5 for specific cycles
8. **Clean old logs** - Archive or remove logs after issue is resolved

## Log Analysis Workflow

### Step 1: Initial Review
- Check total decision cycles
- Look at final state
- Scan for obvious errors or impasses

### Step 2: Identify Problem Region
- Find approximate decision cycle where issue manifests
- Note what state changes happen around that cycle

### Step 3: Create Focused Debug Config
- Target the problem region with specific watch settings
- Add relevant print statements for state inspection

### Step 4: Analyze Detailed Trace
- Run with focused config
- Extract patterns using scripts or manual search
- Form hypotheses about root cause

### Step 5: Verify Hypothesis
- Create even more focused debug config to test hypothesis
- Run and analyze
- Iterate until root cause confirmed

## Future Enhancements

The following capabilities are planned for future development:

- **Interactive log viewer** - GUI for navigating decision cycles
- **Diff visualization** - Side-by-side log comparison with highlighting
- **Pattern library** - Pre-built patterns for common debugging scenarios
- **Performance profiler** - Automated bottleneck identification
- **Regression testing** - Automated comparison of baseline vs. current logs
- **Log compression** - Extract only relevant cycles for large logs

## Example: Complete Analysis Session

```bash
# 1. Generate initial log with issue
# From the project root:
python3 scripts/soar_env.py python3 .dependencies/soar-env-factory/run --environment mastermind --seed 1234 --agent-dir agent > logs/seed-1234.log.txt
# Issue: Agent selects wrong operator at cycle 15

# 2. Create focused debug config (or attach live via use-soar-mcp on port 12121)
cat > logs/issue-cycle15.txt << EOF
issue-cycle15.log.txt
[INITIAL]
watch 3

[LOOP]
print --depth 3 <s> ^operator
preferences <s> ^operator
run -d 1

[END]
stats
EOF

# 3. Run focused trace capture via your project runner
python3 scripts/soar_env.py python3 tests/run_trace.py --config logs/issue-cycle15.txt --seed 1234

# 4. Analyze log using script
python3 .github/skills/analyze-soar-run-logs/scripts/trace_operator_selection.py \
    logs/issue-cycle15.log.txt \
    --cycle 15

# 5. Extract preference info manually
grep -A 10 "Decision Cycle 15" logs/issue-cycle15.log.txt
grep "preferences" logs/issue-cycle15.log.txt

# 6. Identify root cause from output
# Found: Missing better preference for expected operator

# 7. Propose fix, apply after approval, and re-validate
python3 scripts/soar_env.py python3 .dependencies/soar-env-factory/run --environment mastermind --seed 1234 --agent-dir agent
# Success: Operator selection now correct
```

## Related Skills

- **soar-style-conventions** - For understanding production naming patterns in logs
- **create-elaboration-productions** - For debugging elaboration firing issues
- **create-operator-productions** - For debugging operator proposal/application issues
- **create-preference-productions** - For debugging operator selection issues

## Scripts Directory

All analysis scripts are located in:
```
.github/skills/analyze-soar-run-logs/scripts/
```

Each script includes:
- Usage documentation
- Example invocations
- Output format description

See individual script files for detailed documentation (to be implemented).
