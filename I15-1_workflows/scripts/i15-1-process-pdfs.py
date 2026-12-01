
from pathlib import Path

from xrpd_toolbox.i15_1.eiger_500k import EigerDataLoader
from xrpd_toolbox.i15_1.eiger_analysis import _get_background_xy_filepath
from xrpd_toolbox.utils.pdfcurl import send_xy_to_pdfcurl

filenumbers_str = "{{ inputs.parameters.filenumbers }}"
visit_dir = "{{ workflow.parameters.visitdir }}"
beamline = "i15-1"

filenumber_values: list[int] = []
for part in filenumbers_str.split(","):
    part = part.strip()
    if not part:
        continue
    if "-" in part:
        start_str, end_str = part.split("-", 1)
        filenumber_values.extend(range(int(start_str), int(end_str) + 1))
    else:
        filenumber_values.append(int(part))

qmaxinst = float("{{ inputs.parameters.qmaxinst }}")
qmin = float("{{ inputs.parameters.qmin }}")
qmax = float("{{ inputs.parameters.qmax }}")
rmin = float("{{ inputs.parameters.rmin }}")
rmax = float("{{ inputs.parameters.rmax }}")
rstep = float("{{ inputs.parameters.rstep }}")
rpoly = float("{{ inputs.parameters.rpoly }}")
terminationfunctions_str = "{{ inputs.parameters.terminationfunctions }}"
terminationfunctions = (
    None if terminationfunctions_str == "None" else terminationfunctions_str
)
twothetazero = float("{{ inputs.parameters.twothetazero }}")
bgscale = float("{{ inputs.parameters.bgscale }}")
publish = "{{ inputs.parameters.publish }}".lower() == "true"

for filenumber in filenumber_values:
    output_name = f"{beamline}-{filenumber}"
    processed_dir = Path(visit_dir) / "processed" / output_name
    xy_filepaths = (
        sorted(processed_dir.glob("*.xy")) if processed_dir.is_dir() else []
    )

    if not xy_filepaths:
        print(f"No .xy file found for {output_name} in {processed_dir}, skipping")
        continue

    nexus_filepath = Path(visit_dir) / f"{output_name}.nxs"
    eiger_data = EigerDataLoader(nexus_filepath)

    wavelength = eiger_data.get_wavelength()
    composition = eiger_data.get_composition()
    background_file = _get_background_xy_filepath(eiger_data)

    for xy_filepath in xy_filepaths:
        try:
            result = send_xy_to_pdfcurl(
                xy_filepath=xy_filepath,
                composition=composition,
                wavelength=wavelength,
                background_file=background_file,
                qmaxinst=qmaxinst,
                qmin=qmin,
                qmax=qmax,
                rmin=rmin,
                rmax=rmax,
                rstep=rstep,
                rpoly=rpoly,
                terminationfunctions=terminationfunctions,
                twothetazero=twothetazero,
                bgscale=bgscale,
                publish=publish,
            )
            print(f"{xy_filepath}: {result}")
        except Exception as e:
            print(f"{xy_filepath}: failed to send to pdfcurl: {e}")
