PYTHON ?= python3
VENV ?= .venv
PY := $(VENV)/bin/python
COMPOSE ?= docker compose
PORT ?= 8050
HOST ?= 127.0.0.1

.PHONY: setup up migrate demo-data bootstrap-data verify-data index test e2e demo down compose-check refresh
setup:
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install -r requirements.lock
up:
	$(COMPOSE) up --build -d
migrate:
	$(PY) -m alembic upgrade head
demo-data: migrate
	$(PY) -m pipelines.argo.pipeline demo
bootstrap-data: migrate
	$(PY) -m pipelines.argo.pipeline bootstrap
verify-data:
	$(PY) -m pipelines.argo.pipeline verify
index:
	$(PY) -m pipelines.argo.pipeline index
test:
	$(PY) -m pytest -m 'not browser and not live and not postgis'
e2e:
	FLOATCHAT_PYTHON=$(PY) FLOATCHAT_PORT=$(PORT) ./scripts/e2e.sh
demo: bootstrap-data
	$(PY) -m uvicorn apps.api.main:app --host $(HOST) --port $(PORT)
refresh:
	$(PY) -m pipelines.argo.pipeline refresh --year $(or $(YEAR),2023)
down:
	$(COMPOSE) down
compose-check:
	$(COMPOSE) config --quiet

SINCE ?= 2021
.PHONY: sync live
sync: bootstrap-data
	$(PY) -m pipelines.argo.sync --since $(SINCE)
live: bootstrap-data
	@$(PY) -m pipelines.argo.sync --since $(SINCE) --watch & worker=$$!; \
	trap 'kill "$$worker" 2>/dev/null || true' EXIT; \
	$(PY) -m uvicorn apps.api.main:app --host $(HOST) --port $(PORT)
