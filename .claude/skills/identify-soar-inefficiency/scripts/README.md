# Soar Optimizer Scripts

Placeholder scripts for automated Soar performance analysis.

## Scripts

| Script | Status | Purpose |
|--------|--------|---------|
| `identify_expensive_productions.py` | Placeholder | Rank productions by firing count from log output |
| `estimate_match_cost.py` | Placeholder | Estimate match graph cost from `production matches` output |
| `compare_profiles.py` | Placeholder | Compare two profiling logs (before/after) |
| `detect_elaboration_churn.py` | Placeholder | Find retraction/re-assertion oscillation patterns |

## Usage

All scripts accept a Soar log file as their first argument:

```bash
python <script>.py <logfile> [options]
```

See individual script headers for detailed usage.
