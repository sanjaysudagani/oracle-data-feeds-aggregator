#!/usr/bin/env bash
set -euo pipefail

if [ ! -f .env ]; then
  cp .env.example .env
fi

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.main
