#!/usr/bin/env python3
"""extract_memory_usage.py

Parse Soar log/terminal output containing `production memory-usage` snapshots
and extract the peak (maximum) Rete token count observed for each production
across all snapshots in the run.

The `production memory-usage N` command prints the top N productions by current
Rete token count each time it is called. This script finds every such snapshot
in the log, tracks the maximum token count seen for each production, and ranks
them by peak usage.

Usage:
    python extract_memory_usage.py <logfile> [--top N]

Arguments:
    logfile          Path to a file containing `production memory-usage` output
                     (can be a Soar log file or captured terminal output)
    --top N          Show only the top N productions (default: 20)

Output:
    Ranked table of productions by peak Rete token count, with the decision
    cycle at which the peak was observed (if determinable from context).

Example:
    python extract_memory_usage.py logs/profile-match-costs.log.txt --top 15
"""

import re
import sys
import argparse
from collections import defaultdict


def parse_memory_usage(filepath: str) -> dict[str, dict]:
    """Parse all production memory-usage snapshots from a log file.
    
    Returns a dict mapping production name -> {peak_tokens, peak_decision, appearances}
    """
    # Pattern for a memory-usage line: leading whitespace, number, colon, spaces, production name
    mem_line_re = re.compile(r'^\s*(\d+):\s+(\S+)\s*$')
    # Pattern for decision cycle line like "3:    O: O15 (choose-move)"
    decision_re = re.compile(r'^(\d+):\s+O:')
    
    productions = defaultdict(lambda: {'peak_tokens': 0, 'peak_decision': 0, 'appearances': 0})
    current_decision = 0
    
    with open(filepath, 'r') as f:
        for line in f:
            line = line.rstrip()
            
            # Track current decision cycle
            dmatch = decision_re.match(line)
            if dmatch:
                current_decision = int(dmatch.group(1))
                continue
            
            # Parse memory-usage output lines
            mmatch = mem_line_re.match(line)
            if mmatch:
                tokens = int(mmatch.group(1))
                prod_name = mmatch.group(2)
                
                entry = productions[prod_name]
                entry['appearances'] += 1
                if tokens > entry['peak_tokens']:
                    entry['peak_tokens'] = tokens
                    entry['peak_decision'] = current_decision
    
    return dict(productions)


def print_report(productions: dict, top_n: int = 20) -> None:
    """Print a ranked report of productions by peak Rete token count."""
    # Sort by peak tokens descending
    ranked = sorted(productions.items(), key=lambda x: x[1]['peak_tokens'], reverse=True)
    
    if top_n:
        ranked = ranked[:top_n]
    
    print(f"\n{'='*90}")
    print(f"  Production Memory Usage — Peak Rete Token Counts")
    print(f"{'='*90}")
    print(f"  {'Rank':<6}{'Peak Tokens':>12}  {'At Decision':>12}  {'# Snapshots':>12}  {'Production'}")
    print(f"  {'-'*6}{'-'*12}  {'-'*12}  {'-'*12}  {'-'*40}")
    
    for i, (name, data) in enumerate(ranked, 1):
        severity = ""
        if data['peak_tokens'] > 100000:
            severity = " *** CRITICAL"
        elif data['peak_tokens'] > 10000:
            severity = " ** HIGH"
        elif data['peak_tokens'] > 1000:
            severity = " * MODERATE"
        
        print(f"  {i:<6}{data['peak_tokens']:>12,}  {data['peak_decision']:>12}  {data['appearances']:>12}  {name}{severity}")
    
    print(f"{'='*90}")
    
    # Summary
    total_peak = sum(d['peak_tokens'] for d in productions.values())
    critical = sum(1 for d in productions.values() if d['peak_tokens'] > 100000)
    high = sum(1 for d in productions.values() if 10000 < d['peak_tokens'] <= 100000)
    moderate = sum(1 for d in productions.values() if 1000 < d['peak_tokens'] <= 10000)
    
    print(f"\n  Summary:")
    print(f"    Total productions seen: {len(productions)}")
    print(f"    CRITICAL (>100K tokens): {critical}")
    print(f"    HIGH (>10K tokens):      {high}")
    print(f"    MODERATE (>1K tokens):   {moderate}")
    print(f"    Sum of all peak tokens:  {total_peak:,}")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="Extract peak Rete token counts from Soar production memory-usage output"
    )
    parser.add_argument("logfile", help="Path to log file with production memory-usage output")
    parser.add_argument("--top", type=int, default=20, help="Show top N productions (default: 20)")
    
    args = parser.parse_args()
    
    productions = parse_memory_usage(args.logfile)
    
    if not productions:
        print(f"No production memory-usage data found in {args.logfile}")
        print("Make sure the file contains output from 'production memory-usage N' commands.")
        sys.exit(1)
    
    print_report(productions, args.top)


if __name__ == "__main__":
    main()
