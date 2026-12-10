
import json

from xrpd_toolbox.i11.mythen_analysis import run_mythen_analysis
from pathlib import Path

filenumber_str = str("{{ inputs.parameters.filenumber }}")
visit_dir = "{{ workflow.parameters.visitdir }}"

beamline = "i11"
filename = beamline + "-" + filenumber_str + ".nxs"

nexus_filepath = Path(visit_dir) / filename

output_filepaths = run_mythen_analysis(nexus_filepath=str(nexus_filepath))

if not isinstance(output_filepaths, list):

    output_filepaths = [output_filepaths]


with open("/tmp/mythen-output-filepaths.json", "w") as f:
    json.dump([str(p) for p in output_filepaths], f)
