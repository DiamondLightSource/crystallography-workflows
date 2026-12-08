import shutil
from pathlib import Path

filenumber_str = "{{ inputs.parameters.filenumber }}"
index = int("{{ inputs.parameters.index }}")
filename = "{{ inputs.parameters.filename }}"

beamline = "i15-1"
visit_dir = "{{ workflow.parameters.visitdir }}"

src_path = Path("/tmp/calibration_images") / filename

save_folder = Path(visit_dir) / "processed" / f"{beamline}-{filenumber_str}"
save_folder.mkdir(parents=True, exist_ok=True)

output_filename = f"{beamline}-{filenumber_str}_calibration_fit_{index}{src_path.suffix}"
save_filepath = save_folder / output_filename

shutil.copy(src_path, save_filepath)
print(f"Saved calibration fit image {index} to {save_filepath}")
