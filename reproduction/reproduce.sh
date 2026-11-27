#!/usr/bin/env bash
# Regenerates every number, table and figure of the paper from the recorded raw responses in results/raw/.
# No API calls are made. Set SKIP_VENV=1 to use the current Python environment instead of creating .venv-repro.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ "${SKIP_VENV:-0}" != "1" ]; then
  python3 -m venv .venv-repro
  . .venv-repro/bin/activate
  pip install -q -r requirements.txt
fi
python -m pytest -q tests

# Baselines (random admissible partition, monolith) on every instance
python - <<'PY'
import sys, json, os; sys.path.insert(0, "src")
from archprobe.run import instances
from archprobe.baselines import baseline_stats
os.makedirs("results/processed/EXP-005-baselines", exist_ok=True)
json.dump({i["instance"]: baseline_stats(i["domain"]) for i in instances(["L0","L1","L2","L3","L3M"])}, open("results/processed/EXP-005-baselines/baselines.json","w"), indent=1)
PY

EXPS="MORFOGENESE_SOFTWARE-EXP-001 MORFOGENESE_SOFTWARE-EXP-002 MORFOGENESE_SOFTWARE-EXP-003 MORFOGENESE_SOFTWARE-EXP-004 MORFOGENESE_SOFTWARE-EXP-006"
LV="L0 L1 L2 L3 L3M"
# Scoring, metrics and verdicts (main run; credited scoring; threshold sensitivity at 5 and 15)
python src/archprobe/analyze.py --exps $EXPS --levels $LV --primary nocredit --out results/processed/final
python src/archprobe/analyze.py --exps $EXPS --levels $LV --primary credited --out results/processed/final-credited
python src/archprobe/analyze.py --exps $EXPS --levels $LV --primary nocredit --out results/processed/final-pp5 --thr-pp 5 --thr-leak 0.05
python src/archprobe/analyze.py --exps $EXPS --levels $LV --primary nocredit --out results/processed/final-pp15 --thr-pp 15 --thr-leak 0.15
# Exploratory analyses (motifs, capacity proxy, t3 intervals, manual-audit sample) and leak/score coupling
python src/archprobe/exploratory.py --exps $EXPS
python src/archprobe/leak_coupling.py > /dev/null
# Figures 1-3 and markdown/LaTeX table fragments
mkdir -p tables/tex tables/camera-ready
python src/archprobe/figures.py --processed results/processed/final --tag final
python src/archprobe/appendix.py
# Camera-ready analyses: Tables 1-2 (pre-specified vs post hoc L3 split), graph-clustered intervals, RQ3 structure (A3)
python src/archprobe/camera_ready.py --tex-dir tables/camera-ready > results/processed/camera-ready/run.log
echo "OK: results/processed/, figures/, tables/"
