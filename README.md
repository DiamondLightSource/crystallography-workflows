# Crystallography Workflows

Go to: https://argo-cd.workflows.diamond.ac.uk/applications/argocd/i15-1-group

Also see: https://github.com/DiamondLightSource/XRPD-Toolbox 

Navigate to https://workflows.diamond.ac.uk/templates and then filter by Crystallography

# Docs for workflows

https://diamondlightsource.github.io/workflows/docs/

see also the examples shown here:

https://github.com/DiamondLightSource/workflows/tree/main/examples

## testing a workflow from the CLI

Run this from the repository root with your branch checked out. With
`--manifest-type helm` the CLI renders the template from the file on disk (it
finds `Chart.yaml` in the beamline folder), so you test your local version
before it is merged and deployed.

```bash
module load workflows

VISIT_ID="your-visit-id"        # e.g. cy43102-2
FILENUMBER="your-scan-number"   # e.g. 102462

workflows submit --manifest-type helm -s "$VISIT_ID" \
  -p "filenumber=$FILENUMBER" \
  -p "some-argument=some-value" \
  I15-1_workflows/templates/template.yaml
```

Every `-p` must be `NAME=VALUE`, including the scan number: `-p "102462"` fails
with `expected parameter of the form: NAME=VALUE`. Repeat `-p` for each template
parameter you want to override; the rest keep their defaults. If the submit
reports an authentication error, run `kubectl get workflows -n "$VISIT_ID"` to
log in, then submit again. On success it prints a link to the run.

Note that test runs write to the real visit directory (e.g. `processed/`).

# I15-1 total scattering: where results go and how to rerun

`i15-1-total-scattering` runs the whole chain for one sample scan: reduce the
sample, empty capillary and air scans (`i15-1-eiger-self-correction`),
describe the experiment (`experiment.toml`), then the PDF backends
(`i15-1-pdf-vaxadium`, `i15-1-pdf-pdfgetx3`). Each of those templates can also
be submitted on its own.

Results follow the shape of the workflow, reduction then PDF. Each run writes
to its own directory and `processed/<scan>/` holds only links to the latest
successful run of each step:

```
processed/
  workflows/i15-1-N/<workflow run>/self-correction/   one directory per run
    (eiger-correction's output)  experiment.toml  pdf/vaxadium/  pdf/pdfgetx3/
  i15-1-N/
    self-correction/
      latest -> ../../workflows/i15-1-N/<run>/self-correction
      reduced_pattern.h5, report.json, ... -> latest/...
      experiment.toml -> the run that resolved it
      pdf/vaxadium/latest, pdf/pdfgetx3/latest -> the run that made them
    i15-1-N_fastcs_eiger.xy, ...   i15-1-eiger-analysis (xrpd-toolbox), unchanged
  simulations/<key>/               g4diffsim results, shared by every run
```

- Runs are never overwritten, and a step's `latest` moves only when it
  succeeds.
- `experiment.toml` names the run directories of the reduced patterns it
  used, so a PDF records exactly which reduction it came from.
- A new reduction of a scan unlinks that scan's `experiment.toml` and
  `pdf/*/latest`, which were made from the previous reduction. The runs
  themselves stay in `processed/workflows/`.

To rerun:

| To | Submit |
|---|---|
| one PDF backend with the same experiment | `i15-1-pdf-vaxadium` or `i15-1-pdf-pdfgetx3` |
| the PDFs with different sample details | `i15-1-total-scattering` with `capillary` / `overrides` (already reduced scans are not reduced again) |
| the PDFs from an edited experiment | copy `experiment.toml` somewhere you can write, edit it, and give its path as `experiment` (to the umbrella or a backend) |
| some backends only | `i15-1-total-scattering` with `vaxadium` / `pdfgetx3` false |
| the reduction too | `i15-1-total-scattering` with `force-reduction`, or `i15-1-eiger-self-correction` |

# manually building a container images

You must first commit your changes to a repo. Then do this to build the container image:

```bash

podman login ghcr.io -u YOUR_GITHUB_USERNAME -p YOUR_TOKEN

podman build -t ghcr.io/diamondlightsource/crystallography-workflows:NAME .

podman push ghcr.io/diamondlightsource/crystallography-workflows:NAME

```
