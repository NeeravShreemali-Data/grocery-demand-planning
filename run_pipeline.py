"""Rebuild everything from the M5 files. About 45 minutes on 2 CPU cores, nearly all of it model fitting.

    python run_pipeline.py            # everything
    python run_pipeline.py --reports  # reuse saved forecasts; about 1 minute
"""
import subprocess
import sys

STEPS = [["build_db"], ["forecast"], ["review"], ["inventory"], ["ask.evaluate", "--model", "rules", "--score"], ["powerbi"], ["charts"]]

for step, *args in STEPS[2:] if "--reports" in sys.argv else STEPS:
    print(f"\n== {step}", flush=True)
    subprocess.run([sys.executable, "-m", f"src.demand.{step}", *args], check=True)
