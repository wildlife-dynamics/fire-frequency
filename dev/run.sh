#!/bin/bash
# Run the compiled workflow with param.yaml. Set ECOSCOPE_SRC to use tasks from a local ecoscope checkout.
set -e
OUT=${OUT:-/tmp/$(basename "$PWD")/output}
mkdir -p "$OUT"
[ -n "$ECOSCOPE_SRC" ] && export PYTHONPATH="$ECOSCOPE_SRC${PYTHONPATH:+:$PYTHONPATH}"
cd ecoscope-workflows-*-workflow
ECOSCOPE_WORKFLOWS_RESULTS="file://$OUT" exec pixi run ecoscope-workflows-$(basename "$PWD" | sed 's/^ecoscope-workflows-//; s/-workflow$//')-workflow run \
  --config-file ../param.yaml --execution-mode sequential --no-mock-io
