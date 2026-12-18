"""The scans to reduce before the experiment can be resolved: the sample, its
Empty Capillary scan and its Air scan (i15-1-resolve-experiment --scans).

Reduction needs no metadata, so every scan that can be found is reduced, even
when something will stop the experiment being resolved (no Air scan recorded,
say): those problems are warnings here and the resolve step fails on them.
Scans already reduced (processed/<scan>/self-correction/reduced_pattern.h5
exists) are left alone unless force-reduction is true. Given an experiment,
nothing is reduced. Writes /tmp/to-reduce.json for the reduction fan-out: a
list of {"filenumber", "role"}, possibly empty.
"""

import json
import os
import sys
from pathlib import Path

from i15_1_processing_configuration.resolve import scans

visit_dir = Path("{{workflow.parameters.visitdir}}")
scan = visit_dir / "i15-1-{{inputs.parameters.filenumber}}.nxs"
force = "{{inputs.parameters.force-reduction}}".lower() == "true"
experiment = os.environ.get("EXPERIMENT", "").strip()
output = Path("/tmp/to-reduce.json")

if experiment:
    print(f"Experiment given ({experiment}): nothing to reduce")
    output.write_text("[]")
    sys.exit(0)

try:
    found = scans(scan)
except (ValueError, OSError) as e:
    sys.exit(str(e))

to_reduce = []
for s in found.scans:
    if s.scan.parent != visit_dir:
        # reduction runs on this visit's scans only (only it is mounted)
        print(
            f"warning: the {s.role} scan {s.scan} is not in this visit"
            f" ({visit_dir}): not reduced here"
        )
        continue
    reduce = force or not s.reduced
    print(
        f"{s.role:10s} {s.scan.name}: "
        + ("reduce" if reduce else f"already reduced ({s.reduced_pattern})")
    )
    if reduce and all(r["filenumber"] != str(s.filenumber) for r in to_reduce):
        to_reduce.append({"filenumber": str(s.filenumber), "role": s.role})
for problem in found.problems:
    print(f"warning: {problem} (no PDF without it)")

output.write_text(json.dumps(to_reduce))
