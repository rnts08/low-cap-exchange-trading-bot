#!/usr/bin/env bash
set -euo pipefail

python -m backend.service --mode training --duration "${1:-60}"
