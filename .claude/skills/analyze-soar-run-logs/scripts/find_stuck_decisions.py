#!/usr/bin/env python3
"""
Find decision cycles where no operators are selected (agent stuck).

Usage:
    python find_stuck_decisions.py <logfile>
"""

import sys
import re

def find_stuck_cycles(logfile):
    """Find decision cycles with no operator selection."""
    with open(logfile, 'r') as f:
        lines = f.readlines()
    
    in_decision_phase = False
    current_cycle = None
    operators_in_cycle = []
    stuck_cycles = []
    
    for i, line in enumerate(lines):
        # Track current decision cycle number
        dc_match = re.search(r'(\d+):\s+D:', line)
        if dc_match:
            # Save previous cycle if it had no operators
            if current_cycle is not None and len(operators_in_cycle) == 0:
                stuck_cycles.append(current_cycle)
            
            current_cycle = int(dc_match.group(1))
            operators_in_cycle = []
            continue
        
        # Look for operator selection
        if re.search(r'(\d+):\s+O:', line):
            op_match = re.search(r'O\d+\s+\(([^)]+)\)', line)
            if op_match:
                operators_in_cycle.append(op_match.group(1))
    
    # Check last cycle
    if current_cycle is not None and len(operators_in_cycle) == 0:
        stuck_cycles.append(current_cycle)
    
    return stuck_cycles

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python find_stuck_decisions.py <logfile>")
        sys.exit(1)
    
    stuck = find_stuck_cycles(sys.argv[1])
    
    if stuck:
        print(f"Found {len(stuck)} decision cycles with no operator selection:")
        if len(stuck) <= 20:
            print(f"Cycles: {stuck}")
        else:
            print(f"First 10: {stuck[:10]}")
            print(f"Last 10: {stuck[-10:]}")
            print(f"Total range: {stuck[0]} to {stuck[-1]}")
    else:
        print("No stuck cycles found - operators selected in all decisions")
