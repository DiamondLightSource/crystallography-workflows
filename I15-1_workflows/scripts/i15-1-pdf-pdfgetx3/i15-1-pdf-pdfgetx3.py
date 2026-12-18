"""The pdfgetx3 PDF backend: each sample point of experiment.toml to pdfgetx3
(the pdfcurl service), from the reduced pattern files of its scans.

For each sample point, two .xy files (2θ in degrees, intensity: the format of
xrpd-toolbox's reduction) are written to the run directory and sent with
send_xy_to_pdfcurl (dataformat "twotheta"):

- the data: sample - background (the empty instrument, Air);
- pdfgetx3's backgroundfile: container - background, for the point's
  container point (container_points), else the container's single pattern.

pdfgetx3 then computes (sample - air) - bgscale * (container - air). At
bgscale = 1 that is sample - container, what i15-1-process-pdfs computed (its
"background" was the Empty Capillary scan); for other bgscale only the
capillary's scattering is scaled, not the air's, as in vaxadium. With no
background the patterns are sent as they are; with no container the
background is pdfgetx3's backgroundfile.

The composition is sample.formula and the wavelength comes from the beam
energy. Writes pdfgetx3.json (inputs, settings and each response), links
processed/<scan>/<reduction>/pdf/pdfgetx3/latest to the run when every point
succeeded.
"""

import json
import math
import os
import shutil
import sys
import tomllib
from pathlib import Path

import h5py
import numpy as np
from xrpd_toolbox.core import XYEData
from xrpd_toolbox.utils.pdfcurl import PDFCurlResponse, send_xy_to_pdfcurl
from xrpd_toolbox.utils.unit_conversion import beam_energy_to_wavelength

visit_dir = Path("{{workflow.parameters.visitdir}}")
scan_name = "i15-1-{{inputs.parameters.filenumber}}"
experiment_arg = "{{inputs.parameters.experiment}}"
reduction = "{{inputs.parameters.reduction}}"
workflow_name = "{{workflow.name}}"
workflow_url = (
    "https://workflows.diamond.ac.uk/workflows/{{workflow.namespace}}/"
    "{{workflow.namespace}}:{{workflow.name}}:{{workflow.uid}}"
)
terminationfunctions = "{{inputs.parameters.terminationfunctions}}".strip()
settings = {
    "qmaxinst": float("{{inputs.parameters.qmaxinst}}"),
    "qmin": float("{{inputs.parameters.qmin}}"),
    "qmax": float("{{inputs.parameters.qmax}}"),
    "rmin": float("{{inputs.parameters.rmin}}"),
    "rmax": float("{{inputs.parameters.rmax}}"),
    "rstep": float("{{inputs.parameters.rstep}}"),
    "rpoly": float("{{inputs.parameters.rpoly}}"),
    "terminationfunctions": (
        None if terminationfunctions in ("", "None") else terminationfunctions
    ),
    "twothetazero": float("{{inputs.parameters.twothetazero}}"),
    "bgscale": float("{{inputs.parameters.bgscale}}"),
    "publish": "{{inputs.parameters.publish}}".strip().lower() == "true",
}

DEFINITION = "i15-1-reduced-pattern"
CONTRACT_MAJOR = "1"

# under the reduction the PDF is made from: the workflow's shape
run_dir = (
    visit_dir
    / "processed"
    / "workflows"
    / scan_name
    / workflow_name
    / reduction
    / "pdf"
    / "pdfgetx3"
)


def fail(message: str):
    sys.exit(f"i15-1-pdf-pdfgetx3: {message}")


# ------------------------------------------------------- experiment.toml


def absolute(path, base: Path) -> Path:
    path = Path(path).expanduser()
    return path if path.is_absolute() else base / path


def dataset_paths(experiment: dict):
    """(table, key) of every path in the experiment, for making them absolute"""
    components = [experiment.get("sample", {}), *experiment.get("containers", [])]
    for component in components:
        for name in ("dataset", "simulation"):
            if "path" in component.get(name, {}):
                yield component[name], "path"
    if "path" in experiment.get("background", {}):
        yield experiment["background"], "path"


def copy_experiment(source: Path, experiment: dict, destination: Path):
    """The run's own copy, with relative paths made absolute so it stands
    alone (rewritten without comments only if any path was relative)"""
    relative = [
        (table, key)
        for table, key in dataset_paths(experiment)
        if not Path(table[key]).is_absolute()
    ]
    if not relative:
        shutil.copyfile(source, destination)
        return
    import toml  # the image's TOML writer: tomllib only reads

    for table, key in relative:
        table[key] = str(absolute(table[key], source.parent))
    destination.write_text(
        f"# {source}, its paths made absolute by {workflow_name}\n"
        + toml.dumps(experiment)
    )


def wavelength_of(experiment: dict) -> float:
    """Å, from the sample's beam (the top level beam with its overrides)"""
    beam = {**experiment.get("beam", {}), **experiment["sample"].get("beam", {})}
    if beam.get("energy") is None:
        fail("the experiment has no beam.energy")
    units = beam.get("energy_units", "keV").strip()
    if units not in ("keV", "eV"):
        fail(f"beam.energy_units {units!r} is not keV or eV")
    return beam_energy_to_wavelength(float(beam["energy"]), unit=units)


# ------------------------------------------ reduced patterns (contract 1.x)


def text(value) -> str:
    if isinstance(value, bytes):
        return value.decode()
    if isinstance(value, np.ndarray) and value.shape == ():
        return text(value[()])
    return str(value)


def read_applied(group) -> dict:
    """applied/* as a flat dict, to compare the patterns' corrections"""
    values = {}

    def add(name, node):
        if isinstance(node, h5py.Dataset):
            values[name] = text(node[()])

    group.visititems(add)
    return values


def read_patterns(dataset: dict, what: str, base: Path) -> list[dict]:
    """The patterns of a reduced pattern dataset, in file order; dataset.key,
    if given, selects one entry by its label"""
    if dataset.get("source_type") != "reduced_pattern":
        fail(
            f'the {what} dataset must have source_type = "reduced_pattern"'
            f" (this backend reads reduced patterns), not"
            f" {dataset.get('source_type', 'hdf5')!r}"
        )
    path = absolute(dataset["path"], base)
    if not path.is_file():
        fail(f"the {what} reduced pattern {path} does not exist")
    patterns = []
    with h5py.File(path, "r") as f:
        for label, entry in f.items():
            if not isinstance(entry, h5py.Group) or "definition" not in entry:
                continue
            definition = text(entry["definition"][()])
            version = text(entry["contract_version"][()])
            if definition != DEFINITION or version.split(".")[0] != CONTRACT_MAJOR:
                fail(f"{path}:{label} is {definition} {version}, not {DEFINITION} 1.x")
            data = entry["pattern"]
            units = text(data["two_theta"].attrs.get("units", ""))
            if units != "deg":
                fail(f"{path}:{label}: two_theta in {units!r}, expected 'deg'")
            point = entry.get("data_point")
            measured = None
            for name in ("measured", "setpoint"):
                if point is not None and name in point:
                    measured = float(point[name][()])
                    break
            patterns.append(
                {
                    "label": label,
                    "path": path,
                    "two_theta": data["two_theta"][()].astype(float),
                    "intensity": data["intensity"][()].astype(float),
                    "wavelength": float(entry["instrument/beam/wavelength"][()]),
                    "wedge": (
                        float(entry["azimuth/phi_max"][()]),
                        text(entry["azimuth/side"][()]),
                    ),
                    "applied": read_applied(entry["applied"]),
                    "temperature": measured,
                }
            )
    if not patterns:
        fail(f"{path} has no {DEFINITION} entries")
    if dataset.get("key"):
        patterns = [p for p in patterns if p["label"] == dataset["key"]]
        if not patterns:
            fail(f"{path} has no entry {dataset['key']!r} for the {what}")
    return patterns


def single(patterns: list[dict], what: str) -> dict:
    if len(patterns) != 1:
        labels = [p["label"] for p in patterns]
        fail(
            f"the {what} must be one pattern, but {len(patterns)} were found:"
            f" {labels}; choose one with its dataset key"
        )
    return patterns[0]


def check_comparable(sample: dict, other: dict, what: str):
    """Subtracting needs the same 2θ grid, wavelength, wedge and corrections"""
    if other["two_theta"].shape != sample["two_theta"].shape or not np.allclose(
        other["two_theta"], sample["two_theta"]
    ):
        fail(f"the {what} pattern is on a different 2θ grid from {sample['label']}'s")
    if not math.isclose(other["wavelength"], sample["wavelength"], rel_tol=1e-4):
        fail(f"the {what} wavelength differs from {sample['label']}'s")
    if other["wedge"] != sample["wedge"]:
        fail(f"the {what} azimuthal wedge differs from {sample['label']}'s")
    if other["applied"] != sample["applied"]:
        fail(f"the {what} pattern had different corrections from {sample['label']}'s")


def write_xy(path: Path, two_theta: np.ndarray, intensity: np.ndarray):
    """2θ (deg) and intensity, two columns as the .xy files pdfcurl was given
    before. Not XYEData.save_to_xye: its fixed %.6f would cut monitor-normalised
    intensities to a few digits, and its default error column, sqrt(y), is NaN
    where a subtraction went negative."""
    np.savetxt(path, np.column_stack([two_theta, intensity]), fmt="%.10g")


# ------------------------------------------------------------------ main


def main():
    if not reduction or "/" in reduction or reduction.startswith("."):
        fail(f"reduction must be a folder name, not {reduction!r}")
    experiment_path = (
        Path(experiment_arg)
        if experiment_arg
        else visit_dir / "processed" / scan_name / reduction / "experiment.toml"
    )
    if not experiment_path.is_file():
        fail(
            f"no experiment description at {experiment_path}: run"
            " i15-1-resolve-experiment (or i15-1-total-scattering) first, or give"
            " the experiment parameter"
        )
    print(f"Experiment: {experiment_path}")
    print(f"Workflow URL: {workflow_url}")
    experiment = tomllib.loads(experiment_path.read_text(encoding="utf-8"))
    base = experiment_path.parent.absolute()
    sample_cfg = experiment.get("sample", {})
    composition = sample_cfg.get("formula")
    if not composition:
        fail("the experiment has no sample.formula (the composition)")
    if "dataset" not in sample_cfg or "path" not in sample_cfg["dataset"]:
        fail("the experiment has no sample.dataset.path")
    wavelength = wavelength_of(experiment)

    samples = read_patterns(sample_cfg["dataset"], "sample", base)
    background = None
    if experiment.get("background", {}).get("path"):
        background = single(
            read_patterns(experiment["background"], "background", base), "background"
        )
    containers_cfg = experiment.get("containers", [])
    container_cfg = containers_cfg[0] if containers_cfg else {}
    if len(containers_cfg) > 1:
        print("Only the innermost container's data is subtracted")
    container_patterns = (
        read_patterns(container_cfg["dataset"], "container", base)
        if container_cfg.get("dataset", {}).get("path")
        else []
    )
    container_points = {p["sample"]: p for p in experiment.get("container_points", [])}
    if container_points and not container_patterns:
        fail("container_points are given but the container has no dataset")

    run_dir.mkdir(parents=True, exist_ok=True)
    copy_experiment(experiment_path, experiment, run_dir / "experiment.toml")
    (run_dir / "workflow-url.txt").write_text(workflow_url + "\n")
    print(f"Run directory: {run_dir}")
    print(f"Composition {composition}, wavelength {wavelength:.6f} Å")

    by_label = {p["label"]: p for p in container_patterns}
    points, failed = [], []
    for sample in samples:
        label = sample["label"]
        if not math.isclose(sample["wavelength"], wavelength, rel_tol=1e-4):
            fail(
                f"{label} was reduced at {sample['wavelength']:.6f} Å, but the"
                f" experiment's beam energy gives {wavelength:.6f} Å"
            )
        container, point = None, None
        if container_points:
            point = container_points.get(label)
            if point is None or point["container"] not in by_label:
                fail(
                    f"sample point {label!r} has no container point in"
                    f" {container_cfg['dataset']['path']} ({sorted(by_label)})"
                )
            container = by_label[point["container"]]
        elif container_patterns:
            container = single(container_patterns, "container")
        if background is not None:
            check_comparable(sample, background, "background")
        if container is not None:
            check_comparable(sample, container, "container")

        # (sample - air) and (container - air), on the bins valid in all three
        intensity = sample["intensity"].copy()
        bg_intensity = None
        if container is not None:
            bg_intensity = container["intensity"].copy()
        if background is not None:
            intensity -= background["intensity"]
            if bg_intensity is not None:
                bg_intensity -= background["intensity"]
            else:
                bg_intensity = background["intensity"].copy()
        valid = np.isfinite(intensity)
        if bg_intensity is not None:
            valid &= np.isfinite(bg_intensity)
        if not valid.any():
            fail(f"{label} has no bins with data")
        two_theta = sample["two_theta"][valid]

        stem = f"{scan_name}_{label}"
        xy = run_dir / f"{stem}.xy"
        write_xy(xy, two_theta, intensity[valid])
        bg_xy = None
        if bg_intensity is not None:
            bg_xy = run_dir / f"{stem}_background.xy"
            write_xy(bg_xy, two_theta, bg_intensity[valid])

        record = {
            "sample": label,
            "sample_file": str(sample["path"]),
            "container": container["label"] if container else None,
            "container_file": str(container["path"]) if container else None,
            "background_file": str(background["path"]) if background else None,
            "xy": str(xy),
            "backgroundfile": str(bg_xy) if bg_xy else None,
        }
        delta = ""
        if point is not None:
            ts, tc = point.get("sample_temperature"), point.get("container_temperature")
            if ts is not None and tc is not None:
                record["temperature_difference"] = ts - tc
                delta = f" (ΔT {ts - tc:+.1f} {point.get('temperature_units', 'degC')})"
        print(
            f"{label}: {xy.name}"
            + (f", backgroundfile {bg_xy.name}" if bg_xy else ", no background")
            + (f", container point {container['label']}{delta}" if container else "")
        )
        try:
            response = send_xy_to_pdfcurl(
                xy_filepath=str(xy),
                composition=composition,
                wavelength=wavelength,
                background_file=str(bg_xy) if bg_xy else None,
                dataformat="twotheta",
                **settings,
            )
        except Exception as e:  # noqa: BLE001 (report it, carry on with the rest)
            print(f"{label}: pdfcurl failed: {e}")
            record["error"] = str(e)
            failed.append(label)
        else:
            try:
                parsed = PDFCurlResponse.model_validate(response)
            except ValueError as e:
                print(f"{label}: unexpected pdfcurl response: {e}")
                record["response"] = response
                failed.append(label)
            else:
                record["response"] = summarise(parsed, stem)
                if parsed.error:
                    print(f"{label}: pdfcurl error: {parsed.error}")
                    failed.append(label)
                else:
                    print(f"{label}: done (complete: {parsed.complete})")
        points.append(record)

    manifest = {
        "workflow": workflow_name,
        "workflow_url": workflow_url,
        "experiment": str(experiment_path),
        "composition": composition,
        "wavelength": wavelength,
        "dataformat": "twotheta",
        "settings": settings,
        "points": points,
    }
    (run_dir / "pdfgetx3.json").write_text(
        json.dumps(manifest, indent=2, default=str) + "\n"
    )
    shutil.copy(run_dir / "pdfgetx3.json", Path("/tmp") / "pdfgetx3.json")
    if failed:
        fail(f"pdfgetx3 failed for {', '.join(failed)}; latest not updated")
    link_latest()


def summarise(response: PDFCurlResponse, stem: str) -> dict:
    """The response for pdfgetx3.json. Curves returned as data are written to
    <stem>.<type> and recorded by path; curves returned as a path (the
    service's own file) are recorded as they are."""
    summary = response.model_dump(mode="json", exclude={"result"})
    curves = {}
    if response.result is not None:
        for kind in ("iq", "sq", "fq", "gr"):
            curve = getattr(response.result, kind)
            if isinstance(curve, XYEData):
                path = run_dir / f"{stem}.{kind}"
                columns = [curve.x, curve.y]
                if curve.e is not None:
                    columns.append(curve.e)
                np.savetxt(path, np.column_stack(columns), fmt="%.10g")
                curves[kind] = str(path)
            elif curve is not None:
                curves[kind] = curve
    summary["result"] = curves
    return summary


def link_latest():
    """processed/<scan>/<reduction>/pdf/pdfgetx3/latest -> this run, replaced
    atomically"""
    latest_dir = visit_dir / "processed" / scan_name / reduction / "pdf" / "pdfgetx3"
    latest_dir.mkdir(parents=True, exist_ok=True)
    latest = latest_dir / "latest"
    if latest.exists() and not latest.is_symlink():
        fail(f"refusing to replace non-symlink: {latest}")
    staged = latest_dir / f".latest-{workflow_name}-{os.getpid()}"
    staged.symlink_to(os.path.relpath(run_dir, latest_dir))
    os.replace(staged, latest)
    print(f"{latest} -> {run_dir}")


if __name__ == "__main__":
    main()
