# Soar_Debugger_Specialist Config Files for Profiling

Example debug configurations for use with the Soar_Debugger_Specialist harness.

## Understanding Profiling Metrics

These configs help you collect different metrics:

- **Rete Tokens** (`production memory-usage N`) — Working memory elements in the Rete match network; measures memory overhead
- **Partial Match Costs** (`production matches <name>`) — Combinatorial explosion in pattern matching; measures computational cost
- **Firing Counts** (`production firing-counts -f`) — How often each production fires

**Important**: When validating optimizations, measure BOTH Rete tokens and partial match costs. They often show different reduction percentages, with partial match reduction being the better indicator of actual performance gain.

## Configs

| Config | Purpose | Metrics | Log Size |
|--------|---------|---------|----------|
| `profile-baseline.txt` | General profiling — stats + firing counts | Firing counts, stats | Small |
| `profile-watch-firings.txt` | Full firing sequence (watch 4) | Detailed trace | Large |
| `profile-match-memories-costs.txt` | Rete token monitoring per cycle | Rete tokens (via memory-usage) | Large |
| `profile-comprehensive.txt` | All-in-one profiling config | Tokens + counts (+ optional partial matches) | Large |

## Usage

Copy the desired config into your agent's `Soar_Debugger_Specialist/` directory, or reference it directly:

```bash
python3 scripts/soar_env.py python3 <harness>.py debug .github/skills/identify-soar-inefficiency/configs/profile-baseline.txt <seed>
```

### Customizing for Partial Match Analysis

For `profile-match-memories-costs.txt` or `profile-comprehensive.txt`, edit the `[LOOP]` section to add:
```
production matches <specific-production-name>
```

This will output partial match counts for that production at each elaboration phase.

### Example Workflow

1. **Initial screening**: Use `profile-baseline.txt` to identify high-firing productions
2. **Token analysis**: Use `profile-comprehensive.txt` to find productions with high Rete token counts
3. **Detailed analysis**: Edit config to add `production matches <name>` for expensive productions
4. **Validation**: Run same config before and after optimization, compare both Rete tokens AND partial matches
