
import json
import os
import shutil

from xrpd_toolbox.i15_1.eiger_analysis import run_eiger_analysis
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

filenumber_str = str("{{ inputs.parameters.filenumber }}")
visit_dir = "{{ workflow.parameters.visitdir }}"

beamline = "i15-1"
filename = beamline + "-" + filenumber_str + ".nxs"

nexus_filepath = Path(visit_dir) / filename

output_xy = run_eiger_analysis(nexus_filepath=str(nexus_filepath))

output_name = beamline + "-" + filenumber_str

xy_items = []

if isinstance(output_xy, Path):
    xy_artifact_path = f"/tmp/{output_name}.xy"
    shutil.copy(str(output_xy), xy_artifact_path)

    try:
      two_theta, intensity = np.loadtxt(str(output_xy), unpack=True)

      artifact_path = f"/tmp/{output_name}.png"
      plt.figure()
      plt.plot(two_theta, intensity)
      plt.xlabel("2theta (deg)")
      plt.ylabel("Intensity (Arb. Units)")
      plt.title(output_name)
      plt.savefig(artifact_path)
      plt.close()
    except Exception as e:
      print(f"output_xy is not xy? :, {e} skipping plot")

elif isinstance(output_xy, list):
    # move xy files to the shared tmp volume so that a separate
    # plot-eiger-xy task can be fanned out per file, each
    # producing its own individual artifacts
    xy_dir = "/tmp/xy_files"
    os.makedirs(xy_dir, exist_ok=True)
    for idx, src_path in enumerate(output_xy):
        xy_filename = f"{output_name}_{idx}.xy"
        plot_filename = f"{output_name}_{idx}.png"
        shutil.copy(str(src_path), os.path.join(xy_dir, xy_filename))
        xy_items.append(
            {"index": idx, "xy_filename": xy_filename, "plot_filename": plot_filename}
        )

else:
    print("output_xy is None, skipping plot")

with open("/tmp/eiger-xy-items.json", "w") as f:
    json.dump(xy_items, f)
