#!/bin/bash
# Compile spec.yaml. Set ECOSCOPE_SRC to a local ecoscope checkout to use unreleased tasks from it.
flags=$*
[ -n "$ECOSCOPE_SRC" ] && export PYTHONPATH="$ECOSCOPE_SRC${PYTHONPATH:+:$PYTHONPATH}"
pixi run -e compile dot -c
exec pixi run -e compile wt-compiler compile --spec spec.yaml \
  --pkg-name-prefix=ecoscope-workflows \
  --results-env-var=ECOSCOPE_WORKFLOWS_RESULTS \
  --clobber ${flags}
