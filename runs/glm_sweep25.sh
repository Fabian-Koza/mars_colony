#!/bin/bash
# Supervisor: 25 Laeufe mit GLM-5.3-Flash als Modell (Bake-off-Sieger, seeds
# 44-68, duties-v2-Rollen) gegen die q27-Pendants runs/duties2_s*_s30.
# Idempotent: fertige Traces (>=32 Zeilen) werden uebersprungen.
source ~/razia/start.sh
cd ~/marscolonycode
PY=~/razia/mars_colony/.venv/bin/python
seq 44 68 | xargs -P 5 -I{} sh -c "
  f=runs/glm25_s{}.trace.jsonl
  [ -f \$f ] && [ \$(wc -l < \$f) -ge 32 ] && echo 'SKIP glm25 {} (fertig)' && exit 0
  $PY -m crew.run_crew --talk --report --memory memory/logbuch_42_43.json \
    --roles crew/roles_duties2.json --seed {} --sols 30 --parallel \
    --model 'vllm/GLM-5.3-Flash-NVFP4' \
    --out \$f > runs/glm25_s{}.log 2>&1 \
  && echo 'DONE glm25 seed {}' || echo 'FAILED glm25 seed {}'"
echo GLM_SWEEP25_ALL_DONE
