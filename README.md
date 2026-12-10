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

# manually building a container images

You must first commit your changes to a repo. Then do this to build the container image:

```bash

podman login ghcr.io -u YOUR_GITHUB_USERNAME -p YOUR_TOKEN

podman build -t ghcr.io/diamondlightsource/crystallography-workflows:NAME .

podman push ghcr.io/diamondlightsource/crystallography-workflows:NAME

```
