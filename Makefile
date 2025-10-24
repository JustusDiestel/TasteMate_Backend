# ───────────────────────────────
# FastAPI Project Makefile
# ───────────────────────────────

.PHONY: install lint typecheck test check dev clean

PYTHON := .venv/bin/python

# 🎯 Setup & install
install:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements.txt

# 🔍 Linting
lint:
	$(PYTHON) -m flake8 .

# 🧠 Type checking
typecheck:
	$(PYTHON) -m mypy app

# 🧪 Tests
test:
	$(PYTHON) -m pytest -v

# ✅ Run all checks (used before commits)
check: lint typecheck test

# 🚀 Local dev server
dev:
	$(PYTHON) -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 🧹 Cleanup
clean:
	find . -type d -name "__pycache__" -exec rm -r {} +
	find . -type d -name ".pytest_cache" -exec rm -r {} +
	rm -rf .mypy_cache .coverage coverage.xml

# db migrate to new version
migrate:
	alembic upgrade head

# db generate new revision
revision:
	alembic revision --autogenerate -m "$(name)"

# auto format all files
format:
	black .
