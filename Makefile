.PHONY: setup nltk data eda probe test report lint all clean m5-grid m5-summary m5-diagnostics

PY := uv run python
OFFLINE ?= 0

setup: nltk
	uv sync

# Valentine's Coma and Cupid download these on first use (~52 MB). Fetching them here
# keeps the first matcher run fast and makes offline use possible after setup.
nltk:
	$(PY) -c "import nltk, pathlib; d = str(pathlib.Path.home() / 'nltk_data'); [nltk.download(r, quiet=True, download_dir=d) for r in ('punkt_tab','omw-1.4','stopwords','wordnet')]"

data:
	$(PY) -m swsn.download --config data/datasets.yaml $(if $(filter 1,$(OFFLINE)),--offline,)

eda:
	$(PY) -m jupyter nbconvert --to notebook --execute --inplace \
		--ExecutePreprocessor.timeout=900 notebooks/*.ipynb

probe:
	$(PY) -m swsn.probe --protocol evaluation/protocol.yaml

# Full grid: 5 matchers x 5 levels x every pair with transcribed ground truth.
# Writes evaluation/results_attribution.csv and results_cumulative.csv.
bench:
	$(PY) -m swsn.run_benchmark --protocol evaluation/protocol.yaml

figures: bench
	$(PY) -m swsn.figures

# M5: ten seeds, eight matcher configurations, two ladder modes, resumable per seed.
# Protocol v3 writes to evaluation/m5/v3 (see evaluation/m5/protocol.yaml).
m5-grid:
	$(PY) -m swsn.m5 grid

m5-summary:
	$(PY) -m swsn.m5 verify
	$(PY) -m swsn.m5 parity
	$(PY) -m swsn.m5 summarize
	$(PY) -m swsn.m5_report
	$(PY) -m swsn.m5_deck

# The two diagnostics that do not belong in the paired grid.
m5-diagnostics:
	$(PY) -m swsn.l4audit
	$(PY) -m swsn.distribution_repro
	uv run --extra embedding python -m swsn.translation
	uv run --extra embedding python -m swsn.semantic_case

# G1-G5 gate over datasets that have data and a transcribed schema (C-doc only) -> evaluation/triage.json
triage:
	$(PY) -m swsn.triage

notebooks:
	$(PY) notebooks/_build.py

test:
	uv run pytest

lint:
	uv run ruff check src tests

report:
	@echo "Build reports/milestone2-eda.tex with your LaTeX toolchain; figures live in reports/figures/"

all: setup data triage bench figures test eda

clean:
	rm -rf data/raw data/processed data/synthetic .pytest_cache
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
