#!/bin/sh
set -eu

visit_dir="{{workflow.parameters.visitdir}}"
scan_name="i15-1-{{inputs.parameters.filenumber}}"
workflow_name="{{workflow.name}}"
scan_path="$visit_dir/$scan_name.nxs"
# This run's results in its own directory, linked from processed/<scan>/
# self-correction/: every processing method has a folder of its own there
# (PDFs made from this reduction go in self-correction/pdf/<backend>/).
method="self-correction"
scan_dir="$visit_dir/processed/$scan_name"
output_dir="$visit_dir/processed/workflows/$scan_name/$workflow_name/$method"
latest_dir="$scan_dir/$method"
latest_link="$latest_dir/latest"
workflow_url="https://workflows.diamond.ac.uk/workflows/{{workflow.namespace}}/{{workflow.namespace}}:{{workflow.name}}:{{workflow.uid}}"

mkdir -p /tmp/eiger-correction
printf 'Workflow URL: %s\n' "$workflow_url"

set --
if [ -n "$EIGER_GEOMETRY" ]; then set -- "$@" --geometry "$EIGER_GEOMETRY"; fi
if [ -n "$EIGER_DETECTOR" ]; then set -- "$@" --detector "$EIGER_DETECTOR"; fi
if [ -n "$EIGER_MONITOR" ]; then set -- "$@" --monitor "$EIGER_MONITOR"; fi
if [ -n "$EIGER_METADATA" ]; then set -- "$@" --metadata "$EIGER_METADATA"; fi
set -- "$@" --azimuth-range "$EIGER_AZIMUTH_LOW" "$EIGER_AZIMUTH_HIGH"
if [ "$EIGER_ALL_AZIMUTHS" = "true" ]; then set -- "$@" --all-azimuths; fi
set -- "$@" --fit-q-range "$EIGER_FIT_Q_LOW" "$EIGER_FIT_Q_HIGH"
set -- "$@" --q-step-size "$EIGER_Q_STEP_SIZE"
set -- "$@" --iterations "$EIGER_ITERATIONS"
set -- "$@" --two-theta-step-size "$EIGER_TWO_THETA_STEP_SIZE"
if [ -n "$EIGER_Q_MAX" ]; then set -- "$@" --q-max "$EIGER_Q_MAX"; fi
set -- "$@" --angle-tolerance "$EIGER_ANGLE_TOLERANCE"
set -- "$@" --saturation "$EIGER_SATURATION"
set -- "$@" --min-beam-counts "$EIGER_MIN_BEAM_COUNTS"
set -- "$@" --max-repeat-spread "$EIGER_MAX_REPEAT_SPREAD"
set -- "$@" --max-bad-pixel-fraction "$EIGER_MAX_BAD_PIXEL_FRACTION"
set -- "$@" --pixel-gain-clip "$EIGER_PIXEL_GAIN_CLIP"
if [ -n "$EIGER_MAX_PIXEL_GAIN_SIGMA" ]; then set -- "$@" --max-pixel-gain-sigma "$EIGER_MAX_PIXEL_GAIN_SIGMA"; fi
if [ -n "$EIGER_MAX_LARGE_GAIN_PIXELS" ]; then set -- "$@" --max-large-gain-pixels "$EIGER_MAX_LARGE_GAIN_PIXELS"; fi
if [ -n "$EIGER_HEALTH_CONFIG" ]; then set -- "$@" --health-config "$EIGER_HEALTH_CONFIG"; fi
# Empty: eiger-correction's own defaults (and it records where f came from)
if [ -n "$EIGER_POLARIZATION" ]; then set -- "$@" --polarization "$EIGER_POLARIZATION"; fi
if [ -n "$EIGER_DENSITY" ]; then set -- "$@" --density "$EIGER_DENSITY"; fi
set -- "$@" --max-wedge-asymmetry "$EIGER_MAX_WEDGE_ASYMMETRY"
set -- "$@" --overlap-prior-sigma "$EIGER_OVERLAP_PRIOR_SIGMA"
set -- "$@" --overlap-min-pixels "$EIGER_OVERLAP_MIN_PIXELS"
set -- "$@" --overlap-min-bins "$EIGER_OVERLAP_MIN_BINS"
set -- "$@" --overlap-floor "$EIGER_OVERLAP_FLOOR"
set -- "$@" --validation "$EIGER_VALIDATION"
if [ "$EIGER_RAW_AUDIT" = "true" ]; then set -- "$@" --raw-audit; fi
set -- "$@" --diagnostic-range "$EIGER_DIAGNOSTIC_LOW" "$EIGER_DIAGNOSTIC_HIGH"
set -- "$@" --jpeg-dpi "$EIGER_JPEG_DPI"

  run_status=0
  eiger-correction "$scan_path" --output-dir "$output_dir" "$@" || run_status=$?

  if [ -d "$output_dir" ]; then
    cp -R "$output_dir"/. /tmp/eiger-correction/
  fi

  if [ "$run_status" -ne 0 ]; then
    exit "$run_status"
  fi

  printf '%s\n' "$workflow_url" > "$output_dir/workflow-url.txt"

  # Products linked from $latest_dir. A multi-point scan (e.g. a blower
  # temperature series) writes patterns.h5, one XY pair per data point
  # and one point_* directory (calibration + JPEGs) per data point
  # instead of the single-point set. Points skipped for having no beam
  # get no point_* directory or XY files, so only processed points are
  # linked; if every point lacks beam the run has already failed.
  common_products="reduced_pattern.h5 report.json report.md run.log workflow-url.txt"
  if [ -f "$output_dir/patterns.h5" ]; then
    products="patterns.h5 $common_products"
    required="patterns.h5 $common_products"
    point_count=0
    for point_dir in "$output_dir"/point_*/; do
      if [ ! -d "$point_dir" ]; then
        continue
      fi
      point=$(basename "$point_dir")
      products="$products $point ${point}_tth.xy ${point}_q.xy"
      required="$required $point/detector_corrections.h5 ${point}_tth.xy ${point}_q.xy"
      point_count=$((point_count + 1))
    done
    if [ "$point_count" -eq 0 ]; then
      printf 'Multi-point run has no point_* outputs: %s\n' "$output_dir" >&2
      exit 1
    fi
  else
    products="detector_corrections.h5 pattern.h5 pattern_tth.xy pattern_q.xy angle_grouping.jpg azimuth_geometry.jpg detector_response.jpg final_xy.jpg overlap_final_abcd.jpg position_gains.jpg sampling_q.jpg $common_products"
    required="$products"
  fi

  for filename in $required; do
    if [ ! -f "$output_dir/$filename" ]; then
      printf 'Expected output is missing: %s\n' "$output_dir/$filename" >&2
      exit 1
    fi
  done

  mkdir -p "$latest_dir"
  for filename in $products; do
    link_path="$latest_dir/$filename"
    if [ -e "$link_path" ] && [ ! -L "$link_path" ]; then
      printf 'Refusing to replace non-symlink: %s\n' "$link_path" >&2
      exit 1
    fi
  done

  if [ -e "$latest_link" ] && [ ! -L "$latest_link" ]; then
    printf 'Refusing to replace non-symlink: %s\n' "$latest_link" >&2
    exit 1
  fi

  # Drop links from a previous run that this run does not produce (e.g.
  # pattern.h5 after a rerun as multi-point), so none are left dangling.
  for link_path in "$latest_dir"/*; do
    if [ -L "$link_path" ]; then
      case "$(readlink -- "$link_path")" in
        latest/*) rm -- "$link_path" ;;
      esac
    fi
  done

  for filename in $products; do
    ln -s "latest/$filename" "$latest_dir/$filename"
  done

  next_latest="$latest_dir/.latest-$workflow_name-$$"
  ln -s "../../workflows/$scan_name/$workflow_name/$method" "$next_latest"
  mv -Tf -- "$next_latest" "$latest_link"

  # What was made from the previous reduction is out of date: its experiment
  # description and the PDF backends' latest links (the runs stay where they
  # are, in processed/workflows/).
  for link_path in "$latest_dir/experiment.toml" "$latest_dir"/pdf/*/latest; do
    if [ -L "$link_path" ]; then
      printf 'Unlinking, made from the previous reduction: %s\n' "$link_path"
      rm -- "$link_path"
    fi
  done

  # Links this template used to make in processed/<scan>/ itself, before
  # each method had its own folder: they now point at an old run.
  for link_path in "$scan_dir"/*; do
    if [ -L "$link_path" ]; then
      case "$(basename -- "$link_path"):$(readlink -- "$link_path")" in
        latest:../workflows/*|*:latest/*) rm -- "$link_path" ;;
      esac
    fi
  done
