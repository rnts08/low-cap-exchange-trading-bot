#!/usr/bin/env bash
set -euo pipefail

python -m backend.service --mode execution --duration "${1:-60}"
