import os
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

filenumber_str = "{{ inputs.parameters.filenumber }}"
n = int("{{ inputs.parameters.frame }}")
tth = float("{{ inputs.parameters.tth }}")

beamline = "i15-1"
visit_dir = "{{ workflow.parameters.visitdir }}"

frame = np.load(f"/tmp/frames/frame_{n}.npy")

tth_display = f"{tth:.3f}"
tth_file = tth_display.replace(".", "_")
output_filename = f"{beamline}-{filenumber_str}_tth_{tth_file}.png"
artifact_path = f"/tmp/frames/frame_{n}.png"

save_folder = Path(visit_dir) / "processed" / f"{beamline}-{filenumber_str}"
save_folder.mkdir(parents=True, exist_ok=True)

save_filepath = str(save_folder / output_filename)

plt.figure()
plt.imshow(frame)
plt.colorbar()
plt.title(f"{beamline}-{filenumber_str} tth={tth_display}")
plt.savefig(artifact_path)
plt.savefig(save_filepath)
plt.close()
print(f"Saved frame {n} (tth={tth_display}) to {save_filepath}")
