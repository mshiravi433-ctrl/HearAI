#!/usr/bin/env bash
# Everything Vercel needs is already in the repo — no build step for the API.
# This script exists so the build log states clearly what is being deployed.
set -euo pipefail

echo "CardioAI API — Vercel build"
echo "  python:   $(python3 --version)"
echo "  root:     $(pwd)"
echo "  seed dir: data/seed"

count() { python3 -c "import json,sys; print(len(json.load(open(sys.argv[1]))))" "$1"; }
echo "  diseases:      $(count data/seed/diseases.json)"
echo "  drugs:         $(count data/seed/drugs.json)"
echo "  interactions:  $(count data/seed/interactions.json)"
echo "  calculators:   $(count data/seed/calculators.json)"

python3 -c "import sys; sys.path.insert(0,'apps/api'); import app.main; print('  import:   OK')"
echo "Build complete."
