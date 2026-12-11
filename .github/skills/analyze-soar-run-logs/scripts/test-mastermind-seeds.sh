#!/bin/bash

# Simple script to test mastermind seeds
DESCRIPTION="${1:-test}"
DATE=$(date +%Y-%m-%d)
RESULTS_DIR="results"
FULL_RUN_FILE="${RESULTS_DIR}/full-run-${DATE}-${DESCRIPTION}.txt"
SUMMARY_FILE="${RESULTS_DIR}/summary-${DATE}-${DESCRIPTION}.csv"
PYTHON_HARNESS="MasterMind-Environment-PySoarLib.py"
DEBUG_CONFIG_FILE="profile_batch.txt"
#DEBUG_CONFIG_FILE="profile-match-memories-costs.txt"  # Non-default config with more logging for profiling
SEED_START=1000
SEED_END=5999

mkdir -p "${RESULTS_DIR}"

if [[ ! -f "${PYTHON_HARNESS}" ]]; then
    echo "ERROR: ${PYTHON_HARNESS} not found"
    exit 1
fi

echo "Starting tests: ${SEED_START} - ${SEED_END}"
echo ""

> "${FULL_RUN_FILE}"
cat > "${SUMMARY_FILE}" << 'EOF'
seed,success,failure_reason,decisions,elaboration_cycles,production_firings,kernel_cpu_time
EOF

for seed in $(seq ${SEED_START} ${SEED_END}); do
    echo -n "Seed ${seed}... "
    
    output=$(python3 scripts/soar_env.py python3 "${PYTHON_HARNESS}" debug "${DEBUG_CONFIG_FILE}" "${seed}" < /dev/null 2>&1)
    
    echo "=== SEED ${seed} ===" >> "${FULL_RUN_FILE}"
    echo "${output}" >> "${FULL_RUN_FILE}"
    echo "" >> "${FULL_RUN_FILE}"
    
    decisions=$(echo "${output}" | grep "^ *[0-9]* decisions" | tail -1 | awk '{print $1}')
    elaboration_cycles=$(echo "${output}" | grep "^ *[0-9]* elaboration cycles" | tail -1 | awk '{print $1}')
    production_firings=$(echo "${output}" | grep "^ *[0-9]* production firings" | tail -1 | awk '{print $1}')
    kernel_cpu_time=$(echo "${output}" | grep "Kernel CPU Time:" | tail -1 | awk '{print $4}')
    
    if echo "${output}" | grep -q "Game won"; then
        echo "SUCCESS"
        echo "${seed},Y,NA,${decisions},${elaboration_cycles},${production_firings},${kernel_cpu_time}" >> "${SUMMARY_FILE}"
    elif echo "${output}" | grep -q "Duplicate move detected"; then
        echo "DUPLICATE"
        echo "${seed},N,duplicate,${decisions},${elaboration_cycles},${production_firings},${kernel_cpu_time}" >> "${SUMMARY_FILE}"
    elif [ "${decisions}" = "150" ]; then
        echo "TIMEOUT"
        echo "${seed},N,timeout,${decisions},${elaboration_cycles},${production_firings},${kernel_cpu_time}" >> "${SUMMARY_FILE}"
    elif echo "${output}" | grep -q "too long\|exceeded.*20"; then
        echo "TOO LONG"
        echo "${seed},N,too long (20),${decisions},${elaboration_cycles},${production_firings},${kernel_cpu_time}" >> "${SUMMARY_FILE}"
    else
        echo "OTHER"
        echo "${seed},N,unknown,${decisions},${elaboration_cycles},${production_firings},${kernel_cpu_time}" >> "${SUMMARY_FILE}"
    fi
done

echo ""
echo "=== STATISTICS ==="
echo "Results file: ${FULL_RUN_FILE}"
echo "Summary CSV: ${SUMMARY_FILE}"
echo ""

# Parse and display statistics
total=$(tail -n +2 "${SUMMARY_FILE}" | wc -l)
success=$(tail -n +2 "${SUMMARY_FILE}" | grep ",Y," | wc -l)
failed=$((total - success))

echo "Total tests: ${total}"
echo "Successes: ${success} ($(( success * 100 / total ))%)"
echo "Failures: ${failed} ($(( failed * 100 / total ))%)"
echo ""

# Failure breakdown
echo "Failure breakdown:"
duplicate=$(tail -n +2 "${SUMMARY_FILE}" | grep "duplicate" | wc -l)
timeout=$(tail -n +2 "${SUMMARY_FILE}" | grep "timeout" | wc -l)
too_long=$(tail -n +2 "${SUMMARY_FILE}" | grep "too long" | wc -l)
unknown=$(tail -n +2 "${SUMMARY_FILE}" | grep "unknown" | wc -l)

if [ ${duplicate} -gt 0 ]; then echo "  - Duplicate moves: ${duplicate}"; fi
if [ ${timeout} -gt 0 ]; then echo "  - Timeout (150 decisions): ${timeout}"; fi
if [ ${too_long} -gt 0 ]; then echo "  - Too long (>20 turns): ${too_long}"; fi
if [ ${unknown} -gt 0 ]; then echo "  - Unknown: ${unknown}"; fi

echo ""
echo "=== DECISIONS ==="
avg_success=$(tail -n +2 "${SUMMARY_FILE}" | grep ",Y," | awk -F',' '{sum+=$4; count++} END {if (count>0) print int(sum/count); else print 0}')
avg_failure=$(tail -n +2 "${SUMMARY_FILE}" | grep ",N," | awk -F',' '{sum+=$4; count++} END {if (count>0) print int(sum/count); else print 0}')
avg_all=$(tail -n +2 "${SUMMARY_FILE}" | awk -F',' '{sum+=$4; count++} END {if (count>0) print int(sum/count); else print 0}')

echo "Average decisions:"
echo "  - Successful games: ${avg_success}"
echo "  - Failed games: ${avg_failure}"
echo "  - All games: ${avg_all}"

echo ""
echo "Average decisions by failure category:"
if [ ${duplicate} -gt 0 ]; then 
    avg_dup=$(tail -n +2 "${SUMMARY_FILE}" | grep "duplicate" | awk -F',' '{sum+=$4; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Duplicate moves: ${avg_dup}"
fi
if [ ${timeout} -gt 0 ]; then 
    avg_timeout=$(tail -n +2 "${SUMMARY_FILE}" | grep "timeout" | awk -F',' '{sum+=$4; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Timeout (150 decisions): ${avg_timeout}"
fi
if [ ${too_long} -gt 0 ]; then 
    avg_tooL=$(tail -n +2 "${SUMMARY_FILE}" | grep "too long" | awk -F',' '{sum+=$4; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Too long (>20 turns): ${avg_tooL}"
fi
if [ ${unknown} -gt 0 ]; then 
    avg_unknown=$(tail -n +2 "${SUMMARY_FILE}" | grep "unknown" | awk -F',' '{sum+=$4; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Unknown: ${avg_unknown}"
fi

echo ""
echo "=== ELABORATION CYCLES ==="
avg_elab_success=$(tail -n +2 "${SUMMARY_FILE}" | grep ",Y," | awk -F',' '{sum+=$5; count++} END {if (count>0) print int(sum/count); else print 0}')
avg_elab_failure=$(tail -n +2 "${SUMMARY_FILE}" | grep ",N," | awk -F',' '{sum+=$5; count++} END {if (count>0) print int(sum/count); else print 0}')
avg_elab_all=$(tail -n +2 "${SUMMARY_FILE}" | awk -F',' '{sum+=$5; count++} END {if (count>0) print int(sum/count); else print 0}')

echo "Average elaboration cycles:"
echo "  - Successful games: ${avg_elab_success}"
echo "  - Failed games: ${avg_elab_failure}"
echo "  - All games: ${avg_elab_all}"

echo ""
echo "Average elaboration cycles by failure category:"
if [ ${duplicate} -gt 0 ]; then 
    avg_elab_dup=$(tail -n +2 "${SUMMARY_FILE}" | grep "duplicate" | awk -F',' '{sum+=$5; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Duplicate moves: ${avg_elab_dup}"
fi
if [ ${timeout} -gt 0 ]; then 
    avg_elab_timeout=$(tail -n +2 "${SUMMARY_FILE}" | grep "timeout" | awk -F',' '{sum+=$5; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Timeout (150 decisions): ${avg_elab_timeout}"
fi
if [ ${too_long} -gt 0 ]; then 
    avg_elab_tooL=$(tail -n +2 "${SUMMARY_FILE}" | grep "too long" | awk -F',' '{sum+=$5; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Too long (>20 turns): ${avg_elab_tooL}"
fi
if [ ${unknown} -gt 0 ]; then 
    avg_elab_unknown=$(tail -n +2 "${SUMMARY_FILE}" | grep "unknown" | awk -F',' '{sum+=$5; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Unknown: ${avg_elab_unknown}"
fi

echo ""
echo "=== PRODUCTION FIRINGS ==="
avg_prod_success=$(tail -n +2 "${SUMMARY_FILE}" | grep ",Y," | awk -F',' '{sum+=$6; count++} END {if (count>0) print int(sum/count); else print 0}')
avg_prod_failure=$(tail -n +2 "${SUMMARY_FILE}" | grep ",N," | awk -F',' '{sum+=$6; count++} END {if (count>0) print int(sum/count); else print 0}')
avg_prod_all=$(tail -n +2 "${SUMMARY_FILE}" | awk -F',' '{sum+=$6; count++} END {if (count>0) print int(sum/count); else print 0}')

echo "Average production firings:"
echo "  - Successful games: ${avg_prod_success}"
echo "  - Failed games: ${avg_prod_failure}"
echo "  - All games: ${avg_prod_all}"

echo ""
echo "Average production firings by failure category:"
if [ ${duplicate} -gt 0 ]; then 
    avg_prod_dup=$(tail -n +2 "${SUMMARY_FILE}" | grep "duplicate" | awk -F',' '{sum+=$6; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Duplicate moves: ${avg_prod_dup}"
fi
if [ ${timeout} -gt 0 ]; then 
    avg_prod_timeout=$(tail -n +2 "${SUMMARY_FILE}" | grep "timeout" | awk -F',' '{sum+=$6; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Timeout (150 decisions): ${avg_prod_timeout}"
fi
if [ ${too_long} -gt 0 ]; then 
    avg_prod_tooL=$(tail -n +2 "${SUMMARY_FILE}" | grep "too long" | awk -F',' '{sum+=$6; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Too long (>20 turns): ${avg_prod_tooL}"
fi
if [ ${unknown} -gt 0 ]; then 
    avg_prod_unknown=$(tail -n +2 "${SUMMARY_FILE}" | grep "unknown" | awk -F',' '{sum+=$6; count++} END {if (count>0) print int(sum/count); else print 0}')
    echo "  - Unknown: ${avg_prod_unknown}"
fi

echo ""
echo "=== KERNEL CPU TIME ==="
avg_cpu_success=$(tail -n +2 "${SUMMARY_FILE}" | grep ",Y," | awk -F',' '{sum+=$7; count++} END {if (count>0) printf "%.3f", sum/count; else print 0}')
avg_cpu_failure=$(tail -n +2 "${SUMMARY_FILE}" | grep ",N," | awk -F',' '{sum+=$7; count++} END {if (count>0) printf "%.3f", sum/count; else print 0}')
avg_cpu_all=$(tail -n +2 "${SUMMARY_FILE}" | awk -F',' '{sum+=$7; count++} END {if (count>0) printf "%.3f", sum/count; else print 0}')

echo "Average kernel CPU time (seconds):"
echo "  - Successful games: ${avg_cpu_success}"
echo "  - Failed games: ${avg_cpu_failure}"
echo "  - All games: ${avg_cpu_all}"

echo ""
echo "Average kernel CPU time by failure category:"
if [ ${duplicate} -gt 0 ]; then 
    avg_cpu_dup=$(tail -n +2 "${SUMMARY_FILE}" | grep "duplicate" | awk -F',' '{sum+=$7; count++} END {if (count>0) printf "%.3f", sum/count; else print 0}')
    echo "  - Duplicate moves: ${avg_cpu_dup}"
fi
if [ ${timeout} -gt 0 ]; then 
    avg_cpu_timeout=$(tail -n +2 "${SUMMARY_FILE}" | grep "timeout" | awk -F',' '{sum+=$7; count++} END {if (count>0) printf "%.3f", sum/count; else print 0}')
    echo "  - Timeout (150 decisions): ${avg_cpu_timeout}"
fi
if [ ${too_long} -gt 0 ]; then 
    avg_cpu_tooL=$(tail -n +2 "${SUMMARY_FILE}" | grep "too long" | awk -F',' '{sum+=$7; count++} END {if (count>0) printf "%.3f", sum/count; else print 0}')
    echo "  - Too long (>20 turns): ${avg_cpu_tooL}"
fi
if [ ${unknown} -gt 0 ]; then 
    avg_cpu_unknown=$(tail -n +2 "${SUMMARY_FILE}" | grep "unknown" | awk -F',' '{sum+=$7; count++} END {if (count>0) printf "%.3f", sum/count; else print 0}')
    echo "  - Unknown: ${avg_cpu_unknown}"
fi
