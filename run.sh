#!/usr/bin/env sh
set -eu

python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
exec python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

