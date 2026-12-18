"""Prepare a vaxadium run: configuration, g4diffsim macros and the batches to
simulate.

The run directory gets a copy of experiment.toml (relative paths made
absolute), a vaxadium.toml that refers to it, and one macro per component
(vxdm-macros). Each macro is looked up in the visit's simulation cache, keyed
on the macro's commands (which hold the materials, geometry, beam, polarisation,
shell radius and binning), the g4diffsim image and the photon budget. Only
macros not in the cache are simulated: one seeded batch per task, merged
afterwards. A temperature series, or a rerun with other Fourier settings,
reuses the same simulations.

Writes /tmp/batches.json and /tmp/merges.json for the fan-out, and
simulations.json (label -> cache key) in the run directory.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from i15_1_processing_configuration import ExperimentConfiguration
from vaxadium.configurator import VxdmConfigurator

visit_dir = Path("{{workflow.parameters.visitdir}}")
scan_name = "i15-1-{{inputs.parameters.filenumber}}"
experiment_arg = "{{inputs.parameters.experiment}}"
reduction = "{{inputs.parameters.reduction}}"
g4diffsim_image = "{{inputs.parameters.g4diffsim-image}}"
batches = int("{{inputs.parameters.batches}}")
photons_per_batch = int(float("{{inputs.parameters.photons-per-batch}}"))
settings = {
    "qmax": float("{{inputs.parameters.qmax}}"),
    "qmax_inst": float("{{inputs.parameters.qmax-inst}}"),
    "rmin": float("{{inputs.parameters.rmin}}"),
    "rmax": float("{{inputs.parameters.rmax}}"),
    "rstep": float("{{inputs.parameters.rstep}}"),
}

# under the reduction the PDF is made from: the workflow's shape
run_dir = (
    visit_dir
    / "processed"
    / "workflows"
    / scan_name
    / "{{workflow.name}}"
    / reduction
    / "pdf"
    / "vaxadium"
)
cache_dir = visit_dir / "processed" / "simulations"

if not reduction or "/" in reduction or reduction.startswith("."):
    sys.exit(f"reduction must be a folder name, not {reduction!r}")
if batches < 1 or photons_per_batch < 1:
    sys.exit("batches and photons-per-batch must be at least 1")

# experiment.toml: the resolver's (linked from processed/<scan>/<reduction>/)
# unless given
experiment_path = (
    Path(experiment_arg)
    if experiment_arg
    else visit_dir / "processed" / scan_name / reduction / "experiment.toml"
)
if not experiment_path.is_file():
    sys.exit(
        f"no experiment description at {experiment_path}: run"
        " i15-1-resolve-experiment (or i15-1-total-scattering) first, or give"
        " the experiment parameter"
    )
print(f"Experiment: {experiment_path}")
run_dir.mkdir(parents=True, exist_ok=True)
# reading resolves paths relative to the original file, so the copy stands alone
ExperimentConfiguration.from_toml(experiment_path).to_toml(
    run_dir / "experiment.toml", overwrite=True
)

settings_lines = "\n".join(f"{name} = {value!r}" for name, value in settings.items())
config_path = run_dir / "vaxadium.toml"
config_path.write_text(
    f"""\
# Written by the i15-1-pdf-vaxadium workflow ({{workflow.name}})
experiment_file = "experiment.toml"

[settings]
{settings_lines}

[simulation]
directory = "simulations"

[output]
filepath = "results.nxs"
diagnostics_filepath = "results.diagnostics.json"
"""
)
VxdmConfigurator.from_toml(config_path)  # fail here, not after simulating

macros = subprocess.run(
    ["vxdm-macros", str(config_path), "-o", str(run_dir / "macros"), "--force"]
)
if macros.returncode != 0:
    sys.exit(macros.returncode)  # vxdm-macros has said what is missing


def seeds(key: str, n: int) -> list[int]:
    """n distinct seeds in g4diffsim's range (1 to 2**31 - 1), the same for
    every run of one cache key, so a simulation is reproducible from it"""
    found: list[int] = []
    i = 0
    while len(found) < n:
        digest = hashlib.sha256(f"{key}:{i}".encode()).digest()
        seed = int.from_bytes(digest[:4], "big") % (2**31 - 1) + 1
        if seed not in found:
            found.append(seed)
        i += 1
    return found


simulations: dict[str, str] = {}
batch_items: list[dict] = []
merge_items: list[dict] = []
for macro in sorted((run_dir / "macros").glob("*.mac")):
    label = macro.stem
    # the commands only: the header comments name the vaxadium version
    commands = [
        line.strip()
        for line in macro.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    key = hashlib.sha256(
        "\n".join(
            [*commands, g4diffsim_image, f"{batches} x {photons_per_batch}"]
        ).encode()
    ).hexdigest()[:16]
    simulations[label] = key
    cached = cache_dir / key / "simulation.nxs"
    if cached.is_file():
        print(f"{label}: cached, {cached}")
        continue
    print(f"{label}: simulating {batches} x {photons_per_batch:g} photons ({key})")
    batch_dir = run_dir / "batches" / label
    batch_dir.mkdir(parents=True, exist_ok=True)
    for index, seed in enumerate(seeds(key, batches)):
        batch_items.append(
            {
                "label": label,
                "index": index,
                "macro": str(macro),
                "output": str(batch_dir / f"batch_{index:03d}.nxs"),
                "seed": seed,
            }
        )
    merge_items.append(
        {"label": label, "key": key, "macro": str(macro), "batches": str(batch_dir)}
    )

(run_dir / "simulations.json").write_text(json.dumps(simulations, indent=2) + "\n")
Path("/tmp/batches.json").write_text(json.dumps(batch_items))
Path("/tmp/merges.json").write_text(json.dumps(merge_items))
Path("/tmp/run-dir").write_text(str(run_dir))
print(f"{len(merge_items)} of {len(simulations)} simulations to run")
