#!/usr/bin/env bash
# Run the SnapSync server test suite.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .venv/bin/activate ]; then source .venv/bin/activate; fi
exec python -m pytest -v
