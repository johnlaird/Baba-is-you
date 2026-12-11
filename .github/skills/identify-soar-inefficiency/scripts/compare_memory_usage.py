#!/usr/bin/env python3
"""compare_memory_usage.py

Compare memory usage profiles before and after an optimization.

Usage:
    python compare_memory_usage.py <before_log> <after_log> [--top N]
"""

import re
import sys
import argparse
from collections import defaultdict


def parse_memory_usage(filepath):
    """Extract peak tokens for each production."""
    mem_line_re = re.compile(r'^\s*(\d+):\s+(\S+)\s*$')
    decision_re = re.compile(r'^\s*(\d+):\s+O:')
    
    peak_tokens = defaultdict(int)
    current_decision = 0
    
    with open(filepath, 'r') as f:
        for line in f:
            line = line.rstrip()
            
            dmatch = decision_re.match(line)
            if dmatch:
                current_decision = int(dmatch.group(1))
                continue
            
            mmatch = mem_line_re.match(line)
            if mmatch:
                tokens = int(mmatch.group(1))
                prod_name = mmatch.group(2)
                peak_tokens[prod_name] = max(peak_tokens[prod_name], tokens)
    
    return peak_tokens


def compare_profiles(before_log, after_log, top_n=20):
    """Compare memory usage between two profiling runs."""
    
    before = parse_memory_usage(before_log)
    after = parse_memory_usage(after_log)
    
    # Find top productions in before version
    top_before = sorted(before.items(), key=lambda x: x[1], reverse=True)[:top_n]
    
    print("=" * 100)
    print("MEMORY USAGE COMPARISON: BEFORE vs AFTER")
    print("=" * 100)
    print(f"{'Rank':<6}{'Production':<60}{'Before':>15}{'After':>15}{'Change':>12}")
    print("-" * 100)
    
    total_before = 0
    total_after = 0
    
    for i, (prod, before_tokens) in enumerate(top_before, 1):
        after_tokens = after.get(prod, 0)
        total_before += before_tokens
        total_after += after_tokens
        
        change = after_tokens - before_tokens
        pct_change = (change / before_tokens * 100) if before_tokens > 0 else 0
        
        sign = '+' if change >= 0 else '-'
        pct_str = f"{sign}{abs(pct_change):.1f}%"
        
        print(f"{i:<6}{prod:<60}{before_tokens:>15,}{after_tokens:>15,}{pct_str:>12}")
    
    print("-" * 100)
    print(f"{'TOTAL TOP ' + str(top_n):<66}{total_before:>15,}{total_after:>15,}")
    print("=" * 100)
    
    overall_change = total_after - total_before
    overall_pct = (overall_change / total_before * 100) if total_before > 0 else 0
    
    print(f"\nTop {top_n} Total Memory Change: {overall_change:,} tokens ({overall_pct:+.1f}%)")
    print(f"Reduction in expensive productions: {total_before - total_after:,} tokens ({(total_before - total_after) / total_before * 100:.1f}% reduction)")
    
    # Summary statistics
    print(f"\nBefore: {len(before)} unique productions found")
    print(f"After:  {len(after)} unique productions found")


def main():
    parser = argparse.ArgumentParser(
        description="Compare memory usage profiles from two profiling runs"
    )
    parser.add_argument("before_log", help="Path to the before profiling log")
    parser.add_argument("after_log", help="Path to the after profiling log")
    parser.add_argument("--top", type=int, default=20, help="Number of top productions to compare (default: 20)")
    
    args = parser.parse_args()
    
    compare_profiles(args.before_log, args.after_log, args.top)


if __name__ == "__main__":
    main()
