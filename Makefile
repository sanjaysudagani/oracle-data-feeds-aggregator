PYTHON ?= python3

.PHONY: install format lint test run ci-local docker-build docker-up docker-down

install:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements-dev.txt

format:
	ruff format app tests

lint:
	ruff check app tests
	ruff format --check app tests

test:
	python -m pytest -q

run:
	$(PYTHON) -m app.main

ci-local:
	python -m compileall app tests
	ruff format --check app tests
	ruff check app tests
	python -m pytest -q

docker-build:
	docker build -t oracle-data-feeds-aggregator .

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down --remove-orphans
