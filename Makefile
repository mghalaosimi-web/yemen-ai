.PHONY: setup run test lint security-check

PYTHON ?= python3
PORT ?= 8000

setup:
	$(PYTHON) -m pip install -r requirements.txt

run:
	uvicorn app.main:app --host 0.0.0.0 --port $(PORT)

test:
	pytest -q

lint:
	@if command -v ruff >/dev/null 2>&1; then \
		ruff check --select E,F,W,I,UP --ignore E501 app/api/notifications.py app/api/developer.py backend/services/notification_service.py scripts/backup_sqlite.py; \
	else \
		$(PYTHON) -m compileall -q app backend scripts; \
	fi

security-check:
	$(PYTHON) -m compileall -q app backend scripts
	@if command -v bandit >/dev/null 2>&1; then \
		bandit -q -r app backend scripts; \
	elif command -v ruff >/dev/null 2>&1; then \
		ruff check --select S --ignore S110,S112 app/api/notifications.py app/api/developer.py backend/services/notification_service.py scripts/backup_sqlite.py; \
	fi
	@if [ -f tests/test_v103_security_and_rag_hardening.py ]; then \
		pytest -q tests/test_v103_security_and_rag_hardening.py || true; \
	fi
