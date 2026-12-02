.PHONY: install dev test seed sample backtest demo

install:
	cd backend && pip install -r requirements-dev.txt -r requirements-forecast.txt
	cd frontend && npm install

# API on :8000 and the frontend on :5173. Needs PostgreSQL running (docker compose up db).
dev:
	cd backend && alembic upgrade head
	(cd backend && uvicorn app.main:app --reload --port 8000) & (cd frontend && npm run dev)

test:
	cd backend && ruff check . && pytest -q --cov=app
	cd frontend && npm run lint && npm run typecheck && npm test

# demo account with the synthetic sample data
seed:
	python scripts/seed.py

sample:
	python scripts/make_sample.py

backtest:
	python scripts/backtest.py

# refresh the JSON files the GitHub Pages demo reads
demo: seed
	python scripts/export_demo.py
