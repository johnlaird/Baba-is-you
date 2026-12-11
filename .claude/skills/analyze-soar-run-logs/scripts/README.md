# Soar Log Analysis Scripts

This directory contains Python scripts for automated analysis of Soar execution log files.

## Available Scripts

### 1. extract_decision_cycles.py
Extracts decision cycle boundaries and phase transitions.

**Status:** Placeholder - Implementation pending

### 2. count_production_firings.py
Counts production firing frequencies and identifies most active productions.

**Status:** Placeholder - Implementation pending

### 3. trace_operator_selection.py
Traces operator proposals and selections throughout execution.

**Status:** Placeholder - Implementation pending

### 4. compare_logs.py
Compares two log files to identify behavioral differences.

**Status:** Placeholder - Implementation pending

### 5. find_wme_pattern.py
Searches for specific WME patterns across log files.

**Status:** Placeholder - Implementation pending

### 6. generate_execution_summary.py
Generates high-level summary of entire execution.

**Status:** Placeholder - Implementation pending

## Future Scripts

The following scripts are planned for future development:

- extract_impasses.py
- analyze_elaboration_cycles.py
- extract_production_matches.py
- track_preference_changes.py

## Usage Pattern

All scripts follow a consistent usage pattern:

```bash
python <script_name>.py <logfile> [options]
```

See individual script help text for specific options:

```bash
python <script_name>.py --help
```

## Development Notes

When implementing these scripts, follow these guidelines:

1. **Input validation** - Check file exists and is readable
2. **Error handling** - Graceful failures with helpful error messages
3. **Output formats** - Support both console and file output
4. **Performance** - Handle large log files efficiently (streaming, not loading entire file)
5. **Extensibility** - Allow filtering by cycle range, production patterns, etc.

## Testing

Test scripts with logs from:
- logs/
- tests/logs/ (when available)

Ensure scripts handle:
- Different watch levels
- Missing sections
- Malformed log entries
- Very large files (>100MB)
