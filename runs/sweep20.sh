#!/bin/bash
# Supervisor: 20 duty-condition runs (seeds 49-68, 30 sols), 5 parallel.
source ~/razia/start.sh
cd ~/marscolonycode
seq 49 68 | xargs -P 5 -I{} sh -c '
  ~/razia/mars_colony/.venv/bin/python -m crew.run_crew --talk --report \
    --memory memory/logbuch_42_43.json --roles crew/roles_duties.json \
    --seed {} --sols 30 --parallel \
    --out runs/duties_s{}_s30.trace.jsonl > runs/duties_s{}_s30.log 2>&1 \
  && echo "DONE seed {} (exit 0)" || echo "FAILED seed {} (exit $?)"'
echo SWEEP20_ALL_DONE
