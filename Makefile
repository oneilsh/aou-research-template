.PHONY: help install test lint precommit-install run-exp setup-workspace new-exp aou-run cache-list
default: help

# macOS has no `python`, and its system python3 may be older than 3.10.
# Activate a 3.10+ venv first (see GETTING_STARTED.md), or: make install PYTHON=python3.12
PYTHON ?= python3

help:
	@echo "Common targets:"
	@echo "  install           - editable install with dev tools (skips if already installed; FORCE=1 to redo)"
	@echo "  test              - run the fast Python unit suite"
	@echo "  lint              - run pre-commit on all files"
	@echo "  precommit-install - install git hooks + nbstripout filter"
	@echo "  setup-data        - local only: build data/eunomia.duckdb"
	@echo "  run-exp           - run an experiment: SLUG=<slug> (or the next pending one)"
	@echo "  new-exp           - scaffold an experiment: SLUG=<slug>"
	@echo "  setup-workspace   - AoU only: write .workspace_env [CDR=... RUNS_ROOT=... CACHE_ROOT=...]"
	@echo "  aou-run           - AoU only: pull, install, setup if needed, run SLUG=<slug>"
	@echo "  cache-list        - show the cached_query() manifest"

# Skips itself when the console scripts already work: re-running pip on a
# Workbench VM has been seen to hang at "Uninstalling...". FORCE=1 reinstalls
# (do that after pyproject.toml changes, e.g. a new console script).
INSTALL_PROBE = command -v run-experiment && command -v setup-workspace && command -v cache-list && command -v pre-commit
install:
	@if [ -z "$(FORCE)" ] && ( $(INSTALL_PROBE) ) >/dev/null 2>&1; then \
		echo "install: tools already present, skipping (make install FORCE=1 to reinstall)"; \
	else \
		$(PYTHON) -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else "ERROR: need Python 3.10+, got " + sys.version.split()[0] + " ($(PYTHON)). See GETTING_STARTED.md.")' && \
		$(PYTHON) -m pip install -e ".[dev]"; \
	fi

test:
	pytest -q

lint:
	pre-commit run --all-files

precommit-install:
	pre-commit install
	nbstripout --install

# Run an experiment: `make run-exp` (next pending) or `make run-exp SLUG=my-run`.
run-exp:
	run-experiment $(if $(SLUG),--slug $(SLUG),--next)

# Discover Verily Workbench resources into .workspace_env (run inside AoU).
# Installs the R run-path packages first (binaries when available, only if missing).
# Point RUNS_ROOT / CACHE_ROOT at the persistent bucket mount so run outputs and
# cached queries survive a VM rebuild, e.g.
#   make setup-workspace RUNS_ROOT=$$HOME/workspace/<bucket-mount>/runs CACHE_ROOT=$$HOME/workspace/<bucket-mount>/cache
setup-workspace:
	Rscript framework/scripts/ensure_r_packages.R
	setup-workspace $(if $(CDR),--cdr '$(CDR)',) $(if $(RUNS_ROOT),--runs-root '$(RUNS_ROOT)',) $(if $(CACHE_ROOT),--cache-root '$(CACHE_ROOT)',)

# One command per Workbench session: make aou-run SLUG=my-run
# Idempotent: pulls (fast-forward only), installs only if needed, writes
# .workspace_env only if missing (pass CDR/RUNS_ROOT/CACHE_ROOT the first time,
# or delete .workspace_env to redo it), then runs with that environment loaded.
aou-run:
	@test -n "$(SLUG)" || { echo "ERROR: set SLUG=<slug>"; exit 1; }
	git pull --ff-only
	$(MAKE) install
	@test -f .workspace_env || $(MAKE) setup-workspace
	. ./.workspace_env && run-experiment --slug '$(SLUG)'

# Show what's in the query cache ($$CACHE_ROOT, default data/cache).
cache-list:
	@cache-list

.PHONY: new-exp

# Scaffold the next experiment record: make new-exp SLUG=my-run
new-exp:
	@test -n "$(SLUG)" || { echo "ERROR: set SLUG=<kebab-slug>"; exit 1; }
	new-experiment $(SLUG)

.PHONY: setup-data

# Local only: download Eunomia GiBleed CSVs into data/eunomia.duckdb (gitignored). No Java needed.
setup-data:
	Rscript framework/scripts/setup_data.R

# --- Optional meta-process logs (opt-in; see docs/META_process.md) -----------
# Each system is OFF until its artifact exists. `enable-*` scaffolds it (idempotent);
# delete the artifact to turn it back off.
.PHONY: enable-decisions enable-insights enable-reviews enable-meta-process new-decision new-insight

enable-decisions:
	@mkdir -p docs/decisions
	@test -f docs/decisions/README.md || cp framework/meta_process/decisions_README.md docs/decisions/README.md
	@echo "Enabled decisions log at docs/decisions/ (see docs/META_process.md)"

enable-insights:
	@mkdir -p docs/insights
	@test -f docs/insights/README.md || cp framework/meta_process/insights_README.md docs/insights/README.md
	@echo "Enabled insights log at docs/insights/ (see docs/META_process.md)"

enable-reviews:
	@test -f docs/REVIEW_LOG.md || cp framework/meta_process/REVIEW_LOG.md docs/REVIEW_LOG.md
	@echo "Enabled review log at docs/REVIEW_LOG.md (see docs/META_process.md)"

enable-meta-process: enable-decisions enable-insights enable-reviews

# Scaffold a dated log entry (needs the system enabled): make new-decision SLUG=my-choice
new-decision:
	@test -n "$(SLUG)" || { echo "ERROR: set SLUG=<kebab-slug>"; exit 1; }
	new-decision $(SLUG)

new-insight:
	@test -n "$(SLUG)" || { echo "ERROR: set SLUG=<kebab-slug>"; exit 1; }
	new-insight $(SLUG)
