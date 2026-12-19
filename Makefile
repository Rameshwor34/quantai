# QuantAI (roadmap F7) - common commands. On Windows use Git Bash or run the commands directly.
PY ?= .venv/Scripts/python
PY_UNIX ?= .venv/bin/python
ifeq ($(OS),Windows_NT)
PYTHON := $(PY)
else
PYTHON := $(PY_UNIX)
endif

.PHONY: help demo-data audit campaign btcx mine export regimes report pipeline test leak lint web api size lock clean-tmp

help:
	@echo "QuantAI targets:"
	@echo "  demo-data  build synthetic demo datasets + manifest (scripts/build_demo_data.py)"
	@echo "  audit      schema checks + split/bad-tick scan on local panels (scripts/audit_data.py)"
	@echo "  campaign   run the 432-trial campaign, 288 Lab runs, ladder, hypotheses, holdout"
	@echo "  btcx       run the BTC-X graph benchmark (5 seeds) + H3"
	@echo "  mine       run MineAI readings A-D + H4"
	@echo "  export     build public web JSON + leakage status (artifacts/public/web)"
	@echo "  regimes    yearly + volatility-regime breakdown of the honest cell (scripts/run_regimes.py)"
	@echo "  report     build reports/paper.md + figures"
	@echo "  pipeline   demo-data -> audit -> campaign -> btcx -> mine -> export -> regimes -> report"
	@echo "  test       pytest (all tests, including tests/leakage)"
	@echo "  leak       leakage suite only"
	@echo "  lint       ruff check src scripts apps/api tests"
	@echo "  web        npm --prefix apps/web run build (static export -> apps/web/out)"
	@echo "  api        run the FastAPI dev server on 127.0.0.1:8000"
	@echo "  size       folder + Docker disk guard (budget 10 GB)"
	@echo "  lock       re-resolve requirements.lock (needs uv)"

demo-data:
	$(PYTHON) scripts/build_demo_data.py

audit:
	$(PYTHON) scripts/audit_data.py

campaign:
	$(PYTHON) scripts/run_campaign.py

btcx:
	$(PYTHON) scripts/run_btcx.py

mine:
	$(PYTHON) scripts/run_mine.py

export:
	$(PYTHON) scripts/export_web_data.py

regimes:
	$(PYTHON) scripts/run_regimes.py

report:
	$(PYTHON) scripts/build_report.py

pipeline: demo-data audit campaign btcx mine export regimes report

test:
	$(PYTHON) -m pytest -q

leak:
	$(PYTHON) -m pytest -q tests/leakage

lint:
	$(PYTHON) -m ruff check src scripts apps/api tests

web:
	npm --prefix apps/web run build

api:
	@echo "API: http://127.0.0.1:8000/docs  (set QUANTAI_WEB_DATA_DIR to override the web data dir)"
	$(PYTHON) -m uvicorn quantai_api.main:app --app-dir apps/api --host 127.0.0.1 --port 8000

size:
	$(PYTHON) scripts/size_check.py

lock:
	uv pip compile pyproject.toml --extra dev --universal --python-version 3.12 --no-header -o requirements.lock
