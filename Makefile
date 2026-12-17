.PHONY: up test demo bench clean

up:
\tdocker compose up --build -d

test:
\tpython -m pytest -v

demo:
\tpython scripts/demo.py

bench:
\tpython benchmarks/rate_limit_bench.py

clean:
\tfind . -type d -name __pycache__ -prune -exec rm -rf {} +
\tfind . -type d -name .pytest_cache -prune -exec rm -rf {} +
