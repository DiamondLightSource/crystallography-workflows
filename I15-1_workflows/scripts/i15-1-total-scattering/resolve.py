"""Resolve the scan's experiment into experiment.toml, once its scans are
reduced; or, given an experiment, pass it on unchanged.

First the reductions are gated on their report.json: each of the sample,
Empty Capillary and Air scans must have completed (warnings, including the
sub-wedge anisotropy check, are printed but do not stop the run). Then
i15-1-resolve-experiment writes experiment.toml into this workflow's
self-correction run directory, linked from
processed/<scan>/self-correction/experiment.toml, and its path is the output
the PDF backends are given.
"""

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

from i15_1_processing_configuration.resolve import REDUCTION, scans

visit_dir = Path("{{workflow.parameters.visitdir}}")
scan_name = "i15-1-{{inputs.parameters.filenumber}}"
scan = visit_dir / f"{scan_name}.nxs"
# free text, so from the environment rather than substituted into this source
experiment_arg = os.environ.get("EXPERIMENT", "").strip()
capillary = os.environ.get("CAPILLARY", "").strip()
overrides = shlex.split(os.environ.get("OVERRIDES", ""))
run_dir = visit_dir / "processed" / "workflows" / scan_name / "{{workflow.name}}"
run_dir = run_dir / REDUCTION
output = Path("/tmp/experiment")

if experiment_arg:
    given = Path(experiment_arg)
    if not given.is_file():
        sys.exit(f"the experiment {given} does not exist")
    print(f"Experiment given: {given} (not resolved)")
    output.write_text(str(given))
    sys.exit(0)

# the reductions this experiment reads
try:
    found = scans(scan)
except (ValueError, OSError) as e:
    sys.exit(str(e))
failed = []
for s in found.scans:
    report_path = s.reduced_pattern.parent / "report.json"
    try:
        report = json.loads(report_path.read_text())
    except (OSError, ValueError) as e:
        failed.append(f"{s.role} {s.scan.name}: no readable report ({e})")
        continue
    status = report.get("status", "unknown")
    print(f"{s.role:10s} {s.scan.name}: {status}")
    for warning in report.get("warnings", []):
        print(f"  warning: {warning}")
    if not str(status).startswith("completed"):
        failed.append(f"{s.role} {s.scan.name}: eiger-correction status {status}")
if failed:
    sys.exit("reduction did not complete:\n  " + "\n  ".join(failed))

# experiment.toml (the resolver lists everything missing, including
# found.problems, if it cannot describe the experiment)
run_dir.mkdir(parents=True, exist_ok=True)
experiment = run_dir / "experiment.toml"
command = ["i15-1-resolve-experiment", str(scan), "-o", str(experiment), "--force"]
if capillary:
    command += ["--capillary", capillary]
for item in overrides:
    command += ["--set", item]
print("+ " + shlex.join(command), flush=True)
if subprocess.run(command).returncode != 0:
    sys.exit(1)

# processed/<scan>/self-correction/experiment.toml -> this run's (never
# replacing a real file)
link = visit_dir / "processed" / scan_name / REDUCTION / "experiment.toml"
if link.exists() and not link.is_symlink():
    sys.exit(f"Refusing to replace non-symlink: {link}")
link.parent.mkdir(parents=True, exist_ok=True)
target = os.path.relpath(experiment, link.parent)
staging = link.with_name(f".experiment-{{workflow.name}}-{os.getpid()}")
staging.symlink_to(target)
os.replace(staging, link)

output.write_text(str(experiment))
