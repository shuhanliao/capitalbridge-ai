#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then
  exec .venv/bin/python -m capitalbridge "$@"
fi
exec python3.12 -m capitalbridge "$@"
