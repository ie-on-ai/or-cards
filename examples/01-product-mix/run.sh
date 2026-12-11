#!/bin/bash
# Runs this example in a throwaway environment built from requirements.txt (needs uv): the three-product model, then
# the same machine groups with two products drawn on a plane (plane.py).
unset VIRTUAL_ENV
cd "$(dirname "$0")" && uv run --python 3.12 --with-requirements requirements.txt python model.py \
  && uv run --python 3.12 --with-requirements requirements.txt python plane.py
