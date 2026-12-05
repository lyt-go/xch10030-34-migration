.PHONY: install backend frontend scenario

install:
	cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
	cd frontend && npm ci

backend:
	cd backend && ./run.sh

frontend:
	cd frontend && npm run dev

# 存量标识迁移端到端剧情演练（需先启动 backend；脚本仅用 Python 标准库）
scenario:
	python3 backend/scripts/run_migration_scenario.py --base-url http://127.0.0.1:8000 --report-dir .
