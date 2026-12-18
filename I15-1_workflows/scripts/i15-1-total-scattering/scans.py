"""The scans to reduce before the experiment can be resolved: the sample, its
Empty Capillary scan and its Air scan (i15-1-resolve-experiment --scans).

Scans already reduced (processed/<scan>/reduced_pattern.h5 exists) are left
alone unless force-reduction is true. Writes /tmp/to-reduce.json for the
reduction fan-out: a list of {"filenumber", "role"}, possibly empty.
"""

import json
import sys
from pathlib import Path

from i15_1_processing_configuration.resolve import ResolverError, scans

visit_dir = Path("{{workflow.parameters.visitdir}}")
scan = visit_dir / "i15-1-{{inputs.parameters.filenumber}}.nxs"
force = "{{inputs.parameters.force-reduction}}".lower() == "true"

try:
    found = scans(scan)
except (ResolverError, ValueError, OSError) as e:
    sys.exit(str(e))

to_reduce = []
for s in found:
    if s.scan.parent != visit_dir:
        # reduction runs on this visit's scans only (only it is mounted)
        sys.exit(
            f"the {s.role} scan {s.scan} is not in this visit ({visit_dir}):"
            " reduce it there, then give its experiment by hand"
        )
    reduce = force or not s.reduced
    print(
        f"{s.role:10s} {s.scan.name}: "
        + ("reduce" if reduce else f"already reduced ({s.reduced_pattern})")
    )
    if reduce and all(r["filenumber"] != s.filenumber for r in to_reduce):
        to_reduce.append({"filenumber": str(s.filenumber), "role": s.role})

Path("/tmp/to-reduce.json").write_text(json.dumps(to_reduce))
