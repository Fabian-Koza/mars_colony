#!/bin/bash
# Fortsetzung des Bake-off: ueberspringt fertige Traces, arbeitet die restlichen
# Modelle/Seeds ab. Laesst sich beliebig oft neu starten (idempotent).
source ~/razia/start.sh
cd ~/marscolonycode
PY=~/razia/mars_colony/.venv/bin/python
for m in "glm:vllm/GLM-5.3-Flash-NVFP4" "mistral:vllm/Mistral-Large-4-1T-A52B-NVFP4" \
         "q27:vllm/Qwen3.8-27B-FP8" "qflash:vllm/Qwen3.8-Flash-Next-NVFP4" \
         "q4moe:vllm/Qwen4-35B-A3B-FP8" "gemma:vllm/gemma-4-31B-it"; do
  short=${m%%:*}; model=${m#*:}
  seq 44 46 | xargs -P 3 -I{} sh -c "
    f=runs/bake_${short}_s{}.trace.jsonl
    [ -f \$f ] && [ \$(wc -l < \$f) -ge 32 ] && echo 'SKIP bake ${short} {} (fertig)' && exit 0
    $PY -m crew.run_crew --talk --report --memory memory/logbuch_42_43.json \
      --roles crew/roles_duties2.json --seed {} --sols 30 --parallel \
      --model '$model' --out \$f > runs/bake_${short}_s{}.log 2>&1 \
    && echo 'DONE bake ${short} seed {}' || echo 'FAILED bake ${short} seed {}'"
done
echo BAKE_CONT_DONE
