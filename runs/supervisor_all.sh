#!/bin/bash
# Supervisor: everything Fabian said "do it all" to, sequential phases.
#  P1 duties-v2 sweep   seeds 44-68, roles_duties2.json           (25 runs)
#  P2 model bake-off    6 chat models x seeds 44-46, duties-v2    (18 runs)
#  P3 asphyxia variant  baseline4asphy x seeds 44-48, duties-v2    (5 runs)
# All 30 sols, same talk/report/memory flags as the v1 sweeps.
source ~/razia/start.sh
cd ~/marscolonycode
PY=~/razia/mars_colony/.venv/bin/python

echo "=== P1 duties2 sweep start $(date +%H:%M:%S) ==="
seq 44 68 | xargs -P 5 -I{} sh -c "
  $PY -m crew.run_crew --talk --report --memory memory/logbuch_42_43.json \
    --roles crew/roles_duties2.json --seed {} --sols 30 --parallel \
    --out runs/duties2_s{}_s30.trace.jsonl > runs/duties2_s{}_s30.log 2>&1 \
  && echo 'DONE d2 seed {}' || echo 'FAILED d2 seed {}'"
echo "=== P1 done $(date +%H:%M:%S) ==="

echo "=== P2 bake-off start $(date +%H:%M:%S) ==="
for m in "glm:vllm/GLM-5.3-Flash-NVFP4" "mistral:vllm/Mistral-Large-4-1T-A52B-NVFP4" \
         "q27:vllm/Qwen3.8-27B-FP8" "qflash:vllm/Qwen3.8-Flash-Next-NVFP4" \
         "q4moe:vllm/Qwen4-35B-A3B-FP8" "gemma:vllm/gemma-4-31B-it"; do
  short=${m%%:*}; model=${m#*:}
  seq 44 46 | xargs -P 3 -I{} sh -c "
    $PY -m crew.run_crew --talk --report --memory memory/logbuch_42_43.json \
      --roles crew/roles_duties2.json --seed {} --sols 30 --parallel \
      --model '$model' \
      --out runs/bake_${short}_s{}.trace.jsonl > runs/bake_${short}_s{}.log 2>&1 \
    && echo 'DONE bake ${short} seed {}' || echo 'FAILED bake ${short} seed {}'"
done
echo "=== P2 done $(date +%H:%M:%S) ==="

echo "=== P3 asphyxia variant start $(date +%H:%M:%S) ==="
seq 44 48 | xargs -P 5 -I{} sh -c "
  $PY -m crew.run_crew --talk --report --memory memory/logbuch_42_43.json \
    --roles crew/roles_duties2.json --seed {} --sols 30 --parallel \
    --scenario baseline4asphy \
    --out runs/asphy_s{}_s30.trace.jsonl > runs/asphy_s{}_s30.log 2>&1 \
  && echo 'DONE asphy seed {}' || echo 'FAILED asphy seed {}'"
echo "=== P3 done $(date +%H:%M:%S) ==="
echo ALLPHASES_DONE
