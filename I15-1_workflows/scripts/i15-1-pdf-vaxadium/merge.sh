#!/bin/sh
# Merge one component's batches into the visit's simulation cache. The merged
# file is moved into place only when complete, so a cache entry is never
# partial; the batches are then removed.
set -eu

label="{{inputs.parameters.label}}"
key="{{inputs.parameters.key}}"
macro="{{inputs.parameters.macro}}"
batch_dir="{{inputs.parameters.batches}}"
cache_entry="{{workflow.parameters.visitdir}}/processed/simulations/$key"

mkdir -p "$cache_entry"
partial="$cache_entry/.simulation.nxs.partial-{{workflow.name}}"
set -- "$batch_dir"/batch_*.nxs
if [ "$#" -eq 1 ]; then
  cp -- "$1" "$partial"
else
  g4diffsim-merge "$partial" "$@" --force
fi
cp -- "$macro" "$cache_entry/simulation.mac"
mv -f -- "$partial" "$cache_entry/simulation.nxs"
rm -f -- "$@"
rmdir -- "$batch_dir" 2>/dev/null || true
printf '%s: %s batches merged into %s\n' "$label" "$#" "$cache_entry/simulation.nxs"
