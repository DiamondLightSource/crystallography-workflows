
import json
import os
import shutil
from pathlib import Path

from xrpd_toolbox.i15_1.eiger_analysis import do_eiger_goniometer_calibration, get_calibation_fit_images

filenumber_str = str("{{ inputs.parameters.filenumber }}")
visit_dir = "{{ workflow.parameters.visitdir }}"
calibrant_name_str = "{{ inputs.parameters.calibrant_name }}"
calibrant_name = None if calibrant_name_str == "None" else calibrant_name_str

beamline = "i15-1"
filename = beamline + "-" + filenumber_str + ".nxs"

nexus_filepath = Path(visit_dir) / filename

goniometer_model_json, metadata_json = do_eiger_goniometer_calibration(nexus_filepath=str(nexus_filepath),
  calibrant_name=calibrant_name,
  plot_fits=True,
  show_plots=False,
  max_rings=[3, 5, 5, 5, 7, 7, 9, 11, 15, 17, 32, 64],
)

with open("/tmp/goniometer_model.json", "w") as f:
    f.write(goniometer_model_json)

list_of_image_paths = get_calibation_fit_images(nexus_filepath)

# move fit images to shared tmp volume so that a separate
# publish-calibration-image task can be fanned out per image, each
# producing its own individual artifact
image_dir = "/tmp/calibration_images"
os.makedirs(image_dir, exist_ok=True)
image_items = []
for idx, src_path in enumerate(list_of_image_paths):
    dest_filename = f"image_{idx}{Path(src_path).suffix}"
    shutil.copy(src_path, os.path.join(image_dir, dest_filename))
    image_items.append({"index": idx, "filename": dest_filename})

with open("/tmp/calibration-image-items.json", "w") as f:
    json.dump(image_items, f)
