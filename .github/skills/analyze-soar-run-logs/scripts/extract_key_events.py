#!/usr/bin/env python3
"""
Extract decision cycle numbers and key events from Soar log files.

Usage:
    python extract_key_events.py <logfile>
"""

import sys
import re

def extract_events(logfile):
    """Extract decision cycles, operator selections, and key events."""
    with open(logfile, 'r') as f:
        current_cycle = None
        for line in f:
            # Track decision cycles
            dc_match = re.match(r'(\d+):\s+D:\s+(\S+)', line)
            if dc_match:
                current_cycle = dc_match.group(1)
                continue
            
            # Track operator selections
            if 'Operator selected' in line or '=>   (O' in line:
                print(f"Cycle {current_cycle}: {line.strip()}")
            
            # Track game over conditions
            if 'gameover' in line.lower() or 'game won' in line.lower():
                print(f"Cycle {current_cycle}: {line.strip()}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract_key_events.py <logfile>")
        sys.exit(1)
    
    extract_events(sys.argv[1])
