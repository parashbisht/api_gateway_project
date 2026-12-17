.PHONY: up test demo bench clean

up:
	docker compose up --build -d

test:
	python -m pytest -v

demo:
	python scripts/demo.py

bench:
	python benchmarks/rate_limit_bench.py

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type d -name .pytest_cache -prune -exec rm -rf {} +
