#!/bin/bash
# Auto-Finalisierung des GLM-25-Seed-Sweeps (ueberlebt Session-Ende):
#  1) warten bis glm_sweep25.sh + run_crew beendet sind
#  2) report_sweep -> glm25 Payload, Report im Fabian-Layout, node --check Gate
#  3) pair_compare glm25 vs duties2 (q27)
#  4) Zip -> tmpfiles.org, Link nach runs/GLM_REPORT_LINK.txt
source ~/razia/start.sh
cd ~/marscolonycode
PY=~/razia/mars_colony/.venv/bin/python
NODE=$(ls ~/.hermes/tools/node-*/bin/node | head -1)

while pgrep -f "glm_sweep25.sh" >/dev/null || pgrep -f "crew.run_crew" >/dev/null; do
  sleep 120
done
echo "sweep beendet $(date +%H:%M:%S)"

# Fertige Traces (>=32 Zeilen) einsammeln
TRACES=$(for i in $(seq 44 68); do f=runs/glm25_s$i.trace.jsonl;
  [ -f $f ] && [ $(wc -l < $f) -ge 32 ] && echo $f; done)
N=$(echo "$TRACES" | wc -w)
echo "fertige Traces: $N/25"
[ "$N" -lt 20 ] && { echo "FINISH_ABORTED: nur $N Traces"; exit 1; }

$PY -m crew.report_sweep $TRACES runs/glm25_sweep_report.json > runs/glm25_metrics.txt 2>&1
$PY -m crew.make_sweep_report20 runs/glm25_sweep_report.json \
  "duties-v2, Modell GLM-5.3-Flash (neuer Kandidat)" runs/glm25_25seed_report.html \
  "{'a1':'Leo','a2':'Rover','a3':'Ralf','a4':'Coco'}" \
  "Feste Rollen: Leo verteilt, Rover baut, Ralf/Coco sichern Rohstoffe und Deckung."
python3 - <<'EOF'
import re
js = re.search(r'<script>(.*)</'+'script>', open('runs/glm25_25seed_report.html',encoding='utf-8').read(), re.S).group(1)
open('/tmp/glmchk.js','w',encoding='utf-8').write(js)
EOF
$NODE --check /tmp/glmchk.js || { echo "FINISH_ABORTED: JS-Gate fehlgeschlagen"; exit 1; }

$PY -m crew.pair_compare runs/glm25_sweep_report.json runs/duties2_sweep_report.json \
  "GLM-5.3-Flash" "Qwen3.8-27B (alt)" runs/pair_glm25_vs_q27.json | tee runs/GLM_PAIR_SUMMARY.txt

python3 -c "
import zipfile
z = zipfile.ZipFile('runs/glm25_sweep_report_fab.zip','w',zipfile.ZIP_DEFLATED)
z.write('runs/glm25_25seed_report.html')
z.write('runs/pair_glm25_vs_q27.json')
z.write('runs/GLM_PAIR_SUMMARY.txt')
z.close()"
URL=$(curl -s -F file=@runs/glm25_sweep_report_fab.zip https://tmpfiles.org/api/v1/upload \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['data']['url'])")
echo "$URL" > runs/GLM_REPORT_LINK.txt
echo "UPLOAD_DONE $URL"
