"""Run vaxadium on the prepared configuration with the cached simulations,
then link the run from processed/<scan>/<reduction>/pdf/vaxadium/."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

visit_dir = Path("{{workflow.parameters.visitdir}}")
scan_name = "i15-1-{{inputs.parameters.filenumber}}"
run_dir = Path("{{inputs.parameters.run-dir}}")
reduction = "{{inputs.parameters.reduction}}"
cache_dir = visit_dir / "processed" / "simulations"
workflow_url = (
    "https://workflows.diamond.ac.uk/workflows/{{workflow.namespace}}/"
    "{{workflow.namespace}}:{{workflow.name}}:{{workflow.uid}}"
)
print(f"Workflow URL: {workflow_url}")

# simulations/<label>.nxs, where vaxadium.toml's [simulation] directory points
simulations = json.loads((run_dir / "simulations.json").read_text())
sim_dir = run_dir / "simulations"
sim_dir.mkdir(exist_ok=True)
missing = []
for label, key in simulations.items():
    cached = cache_dir / key / "simulation.nxs"
    if not cached.is_file():
        missing.append(str(cached))
        continue
    link = sim_dir / f"{label}.nxs"
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(cached)
if missing:
    sys.exit(f"simulations missing from the cache: {', '.join(missing)}")
shutil.rmtree(run_dir / "batches", ignore_errors=True)

status = subprocess.run(["vxdm-run", "-c", str(run_dir / "vaxadium.toml")]).returncode
(run_dir / "workflow-url.txt").write_text(workflow_url + "\n")
for name in ("results.nxs", "results.diagnostics.json"):
    if (run_dir / name).exists():
        shutil.copy(run_dir / name, Path("/tmp") / name)
if status != 0:
    sys.exit(status)

# processed/<scan>/<reduction>/pdf/vaxadium/latest -> this run, replaced atomically
latest_dir = visit_dir / "processed" / scan_name / reduction / "pdf" / "vaxadium"
latest_dir.mkdir(parents=True, exist_ok=True)
latest = latest_dir / "latest"
if latest.exists() and not latest.is_symlink():
    sys.exit(f"refusing to replace non-symlink: {latest}")
staged = latest_dir / f".latest-{{workflow.name}}-{os.getpid()}"
staged.symlink_to(os.path.relpath(run_dir, latest_dir))
os.replace(staged, latest)
print(f"{latest} -> {run_dir}")
