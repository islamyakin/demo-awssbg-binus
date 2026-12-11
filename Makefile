VENV ?= .venv
PY = $(VENV)/bin/python

.PHONY: install test run

install:
	python3 -m venv $(VENV)
	$(PY) -m pip install -r requirements-dev.txt

test:
	$(PY) -m pytest -q

run:
	$(PY) -m flask --app wsgi run --debug
