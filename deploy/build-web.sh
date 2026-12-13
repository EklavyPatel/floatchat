#!/bin/sh
set -eu
python -m pip install -r requirements.cloud.txt
python -m alembic upgrade head
if test -n "${SUPABASE_PROJECT_REF:-}"; then
  python -m pip install -r deploy/storage.txt
  python -m pipelines.argo.cloud restore
else
  python -m pipelines.argo.pipeline bootstrap
fi
python -m pipelines.argo.pipeline verify
