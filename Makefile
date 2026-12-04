.PHONY: install test run bench docker-build docker-run docker-test docker-bench clean

IMAGE := yubi-bondengine

install:   ## create .venv from the lockfile (Python 3.12.15, pinned dev tools)
	uv sync --frozen

test:      ## full test suite: golden, QuantLib cross-check, Hypothesis, edge and adversarial
	uv run --frozen pytest

run:       ## end to end on sample data, then a seeded 10,000-bond market (< 3 min)
	uv run --frozen python -m bondengine demo

bench:     ## 100k-bond benchmark -> out/bench_results.{md,json}
	uv run --frozen python -m bondengine bench

docker-build:
	docker build -t $(IMAGE) .

docker-run: docker-build
	docker run --rm $(IMAGE)

docker-test: docker-build
	docker run --rm $(IMAGE) pytest

docker-bench: docker-build
	docker run --rm $(IMAGE) python -m bondengine bench

clean:
	rm -rf out .pytest_cache .hypothesis
