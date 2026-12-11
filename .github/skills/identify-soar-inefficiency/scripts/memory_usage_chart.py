#!/usr/bin/env python3
"""memory_usage_chart.py

Parse Soar production memory-usage profiling output and generate a line chart
showing how the top N productions' Rete token counts change across decisions.

Usage:
    python memory_usage_chart.py <logfile> [--top N] [--output FILE]

Arguments:
    logfile          Path to log file with production memory-usage snapshots
    --top N          Number of top productions to plot (default: 20)
    --output FILE    Save chart to FILE (default: memory-usage-chart.png)

Example:
    python memory_usage_chart.py logs/memory-usage-seed-1100.txt --top 20 --output memory-chart.png
"""

import re
import sys
import argparse
from collections import defaultdict
import matplotlib.pyplot as plt
import pandas as pd


def parse_memory_usage_timeseries(filepath: str) -> tuple[dict, list]:
    """Parse memory-usage snapshots with decision context.
    
    Returns:
        (time_series_dict, decision_list) where:
        - time_series_dict: {production_name: {decision: tokens, ...}, ...}
        - decision_list: sorted list of decision numbers encountered
    """
    mem_line_re = re.compile(r'^\s*(\d+):\s+(\S+)\s*$')
    decision_re = re.compile(r'^\s*(\d+):\s+O:')
    
    time_series = defaultdict(dict)
    current_decision = 0
    decisions_seen = set()
    
    with open(filepath, 'r') as f:
        for line in f:
            line = line.rstrip()
            
            # Track current decision cycle
            dmatch = decision_re.match(line)
            if dmatch:
                current_decision = int(dmatch.group(1))
                decisions_seen.add(current_decision)
                continue
            
            # Parse memory-usage output lines
            mmatch = mem_line_re.match(line)
            if mmatch:
                tokens = int(mmatch.group(1))
                prod_name = mmatch.group(2)
                time_series[prod_name][current_decision] = tokens
    
    decision_list = sorted(decisions_seen)
    return dict(time_series), decision_list


def create_chart(time_series: dict, decision_list: list, top_n: int = 20, output_file: str = None) -> None:
    """Create a line chart of memory usage over decisions for the top N productions."""
    
    # Find top N productions by peak memory
    peak_tokens = {prod: max(tokens.values()) for prod, tokens in time_series.items()}
    top_prods = sorted(peak_tokens.items(), key=lambda x: x[1], reverse=True)[:top_n]
    top_prod_names = [name for name, _ in top_prods]
    
    # Build a DataFrame for easier plotting
    data = {}
    for prod_name in top_prod_names:
        # Fill in memory for each decision (0 if not present)
        tokens = [time_series[prod_name].get(d, 0) for d in decision_list]
        data[prod_name] = tokens
    
    df = pd.DataFrame(data, index=decision_list)
    
    # Create the plot
    fig, ax = plt.subplots(figsize=(16, 10))
    
    # Plot each production as a line
    for prod_name in top_prod_names:
        ax.plot(decision_list, df[prod_name], label=prod_name, linewidth=2, alpha=0.7)
    
    ax.set_xlabel('Decision Cycle', fontsize=12, fontweight='bold')
    ax.set_ylabel('Rete Token Count (Memory Usage)', fontsize=12, fontweight='bold')
    ax.set_title(f'Memory Usage Over Time — Top {top_n} Productions (Seed 1100)', fontsize=14, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(loc='upper left', fontsize=9, bbox_to_anchor=(1.01, 1), ncol=1)
    
    # Format y-axis with commas for readability
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{int(x):,}'))
    
    # Adjust layout to prevent label cutoff
    plt.tight_layout()
    
    # Save or show
    if output_file:
        plt.savefig(output_file, dpi=150, bbox_inches='tight')
        print(f"Chart saved to {output_file}")
    else:
        plt.show()
    
    # Print summary
    print(f"\nTop {top_n} Productions by Peak Memory Usage:")
    print(f"{'Rank':<6}{'Peak Tokens':>15}{'Production'}")
    print(f"{'-'*6}{'-'*15}{'-'*60}")
    for i, (prod_name, peak) in enumerate(top_prods, 1):
        print(f"{i:<6}{peak:>15,}{prod_name}")


def main():
    parser = argparse.ArgumentParser(
        description="Chart Rete token usage over decisions for top productions"
    )
    parser.add_argument("logfile", help="Path to log file with production memory-usage snapshots")
    parser.add_argument("--top", type=int, default=20, help="Number of top productions (default: 20)")
    parser.add_argument("--output", help="Save chart to FILE (default: display in window)")
    
    args = parser.parse_args()
    
    print(f"Parsing {args.logfile}...")
    time_series, decision_list = parse_memory_usage_timeseries(args.logfile)
    
    if not time_series:
        print(f"No production memory-usage data found in {args.logfile}")
        sys.exit(1)
    
    print(f"Found {len(time_series)} productions across {len(decision_list)} decisions")
    print(f"Creating chart for top {args.top} productions...")
    
    create_chart(time_series, decision_list, args.top, args.output)


if __name__ == "__main__":
    main()
