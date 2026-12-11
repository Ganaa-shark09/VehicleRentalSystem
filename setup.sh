#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py check
printf '\nSetup finished. Create an administrator with manage.py createsuperuser, then run bash start.sh to launch.\n'
