#!/bin/bash
# Supervisor: 25 no-roles (plain) runs, seeds 44-68, 30 sols, 5 parallel.
# Same flags as the duties sweep except --condition plain (no roles, no duty
# text; rationale still requested — fair comparison per d8d1f5b).
source ~/razia/start.sh
cd ~/marscolonycode
seq 44 68 | xargs -P 5 -I{} sh -c '
  ~/razia/mars_colony/.venv/bin/python -m crew.run_crew --condition plain --talk \
    --report --memory memory/logbuch_42_43.json \
    --seed {} --sols 30 --parallel \
    --out runs/plain_s{}_s30.trace.jsonl > runs/plain_s{}_s30.log 2>&1 \
  && echo "DONE seed {} (exit 0)" || echo "FAILED seed {} (exit $?)"'
echo SWEEP25PLAIN_ALL_DONE
