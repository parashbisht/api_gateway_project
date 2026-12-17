.PHONY: up run test demo bench clean

up:
	docker compose up --build -d

run:
	uvicorn app.main:app --reload --port 8000

test:
	python -m pytest -v

demo:
	python scripts/demo.py

bench:
	python benchmarks/rate_limit_bench.py

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type d -name .pytest_cache -prune -exec rm -rf {} +
