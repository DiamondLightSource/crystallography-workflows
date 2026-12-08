
import json
import os

import numpy as np

from xrpd_toolbox.i15_1.eiger_500k import EigerDataLoader
from xrpd_toolbox.utils.utils import wait_for_finished_file

filenumber_str = "{{ inputs.parameters.filenumber }}"

beamline = "i15-1"
filename = f"{beamline}-{filenumber_str}.nxs"
visit_dir = "{{ workflow.parameters.visitdir }}"
filepath = os.path.join(visit_dir, filename)

wait_for_finished_file(filepath)

eiger_data = EigerDataLoader(filepath)
mask = eiger_data.get_mask(as_nan=True)

frames = eiger_data.get_frames(mask=True, normalise=True)
tth_positions = eiger_data.get_unique_tth_positions()
n_frames = len(frames)
print(f"Got {n_frames} frame(s) from {filepath}")

# stash the raw frames on the shared tmp volume so that a separate
# plot-frame task can be fanned out per frame, each producing its
# own individual artifact
frame_dir = "/tmp/frames"
os.makedirs(frame_dir, exist_ok=True)
for n, frame in enumerate(frames):
    frame = frame * mask
    np.save(os.path.join(frame_dir, f"frame_{n}.npy"), frame)

frame_items = [{"index": n, "tth": float(tth)} for n, tth in enumerate(tth_positions)]
with open("/tmp/frame-indices.json", "w") as f:
    json.dump(frame_items, f)
