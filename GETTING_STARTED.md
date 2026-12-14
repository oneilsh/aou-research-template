# Getting started

This walks the whole loop once, on synthetic data, before you touch any real
data. A colleague can read it top to bottom; or open it with Claude and ask it
to walk you through.

## 1. Install the Python tooling

Do this on your local machine after cloning the repo. You need **Python 3.10+**.
macOS has no `python` command and its system `python3` is 3.9, so make a venv
from a newer Python first (e.g. `brew install python@3.12`):

```bash
python3.12 -m venv .venv
```

```bash
source .venv/bin/activate
```

Then in the repo dir:

```bash
make install            # Python infra + dev tools (skips itself if already installed)
make precommit-install  # git hooks that block data/secrets and strip notebooks
```

Outside a venv you can point the Makefile at a specific interpreter:
`make install PYTHON=python3.12`.

## 2. Install R and the demo's R packages

The included demo experiment runs an analysis on OMOP-shaped synthetic data
locally (OHDSI's Eunomia "GiBleed" dataset), or in the AoU workbench against the
real CDR. Letting your agent run code against local data means it can finish the
write/test/debug loop without a round-trip to AoU.

**Use a current R: 4.4 at minimum, ideally the latest release.** CRAN only
publishes prebuilt macOS/Windows packages for recent R versions. On older R
(e.g. 4.1), `duckdb` and `bigrquery` fall back to source builds, and `duckdb`
usually fails to compile. Check with `R --version`.

```bash
R -e 'install.packages(c("DBI","duckdb","bigrquery","digest","yaml"), repos="https://cloud.r-project.org")'
```

No Java is needed. The fixture is loaded straight from CSVs into DuckDB.

## 3. Build the local synthetic dataset

```bash
make setup-data
```

This downloads OHDSI's public Eunomia GiBleed CSVs and loads them into
`data/eunomia.duckdb` (gitignored, so nothing is committed). It's a real
OMOP-shaped database you can query exactly like the CDR. Column types are
inferred by DuckDB, not taken from the CDM DDL, which is fine for development.

Known fixture quirk: GiBleed has 2,649 `observation_period` rows with no
matching `person`. That's the data, not a bug in your join.

## 4. Run the demo experiment locally

```bash
make run-exp SLUG=demo
```

This runs experiment `2026-06-19-demo`: a t-test of per-person condition counts
between the two most populous gender groups (labeled from the `concept` table),
plus one aggregate plot. Look at what it wrote:

- `experiments/2026-06-19-demo/runs/summary.md`: the scrubbed record. This is what's
  safe to copy back. Notice it has the t-test and CI, but no per-person rows. Each
  session ends with a count of lines the scrubber dropped, so you can tell if
  something you expected went missing.
- `experiments/2026-06-19-demo/runs/demo_effect.png`: an aggregate-only plot.

The query in `experiments/2026-06-19-demo/demo_cohort.sql` returns per-person rows,
but those stay inside the R process; only aggregates are printed, so only
aggregates land in `summary.md`. That's the safety model in miniature.

## 5. The same code in AoU

Inside Verily Workbench, add your cloned repo as a "resource"; it will be loaded into `~/repos/<reponame>/` in
the workbench. If you linked GitHub *after* the VM started, the repo won't have
been cloned: run `wb git clone --all` (a VM restart may be needed before the SSH
keys work).

Use the command-line! Claude et al. are very handy with bash and scripts, no need to tie yourself
to notebooks.

The first time on a VM, discover the workspace and point outputs at the
persistent bucket mount. **VMs get rebuilt, and anything on the VM disk
(including `experiments/*/runs/`) is lost with them.**

```bash
make setup-workspace RUNS_ROOT=$HOME/workspace/<bucket-mount>/runs CACHE_ROOT=$HOME/workspace/<bucket-mount>/cache
```

That installs the R packages the BigQuery path needs (`DBI`, `bigrquery`,
`digest`, `yaml`: only the missing ones, as precompiled binaries via Posit
Package Manager when your image's distro is detected), and writes your
project, CDR, buckets and the two roots to `.workspace_env`. The laptop
`install.packages` in step 2 isn't needed in AoU.

If the workspace references several BigQuery datasets (the CDR plus HealthKit,
NLP, `prep_*` and so on), `setup-workspace` picks the one named like a CDR
release (`C2024Q3R5`). If it can't tell, it lists them and asks you to choose:
`make setup-workspace CDR='<project>.<dataset>' RUNS_ROOT=...`.

After that, each session is one command:

```bash
make aou-run SLUG=demo
```

That pulls (fast-forward only), installs only if needed, runs `setup-workspace`
only if `.workspace_env` is missing, and runs the experiment with
`.workspace_env` loaded. With `RUNS_ROOT` set, outputs go to
`$RUNS_ROOT/<experiment-folder>/` (e.g. `.../runs/2026-06-19-demo/summary.md`)
instead of `experiments/<exp>/runs/`.

`pick_connection()` (in `framework/shared/utilities.R`) sees `WORKSPACE_CDR` is
set and connects to BigQuery instead of DuckDB. The same `demo_cohort.sql` runs
against the real CDR. Review the `summary.md`, then copy the aggregate result back
to your laptop / the agent.

Note on SQL: the demo SQL is kept simple so one query runs on both DuckDB and
BigQuery. A real analysis may need dataset-qualified table names in BigQuery;
adjust the SQL for the AoU path if so.

Note on big integers: BigQuery `INT64` arrives in R as `integer64` (from the
`bit64` package), because R's own integers overflow to `NA` above ~2.1 billion.
That covers row counts of large wearables tables. Convert with `as.numeric()`
before modelling (`t.test`, `lm`, ...).

### Small counts and large queries

- **Small counts.** AoU's dissemination policy forbids showing participant
  counts of 1 to 20. Print every count through `fmt_count(n)` (in
  `framework/shared/utilities.R`), which renders those as `<=20` and adds
  thousands separators.
- **Query cache.** For expensive queries (wearables tables run to billions of
  rows), `cached_query(con, sql, "name", experiment = cfg$experiment)` saves the
  result under `CACHE_ROOT` (default `data/cache/`, gitignored), keyed on the CDR
  and the exact SQL, so an edited query or a new CDR release makes a fresh entry.
  `make cache-list` shows what's there and which experiment made it. The cache
  stays inside the secure environment; prefer caching aggregates.

## 6. Your own experiment

You can create a new experiment *locally* with:

```bash
make new-exp SLUG=my-question
```

This creates `experiments/<today>-my-question/` (a dated folder) with a
`config.yaml`, `README.md`, and runnable stubs `analysis.R` and `cohort.sql`.
Replace the stubs with your analysis (or point `entrypoint` at a script anywhere
repo-relative), and `make run-exp SLUG=my-question`. The runner tells your script
where to write (`out_dir`) and which experiment it is (`experiment`) through its
config.

Commit, push to GitHub, then `make aou-run SLUG=my-question` in the workbench.

**PRO TIP**: Have your agent create and manage your experiments. You can copy printed (aggregated)
logs and other info and paste it back to your agent to close the loop.


## 7. Optional: keep the reasoning legible

As a repo grows under heavy agent assistance, the code accumulates faster than
the *why* behind it. Three opt-in logging systems keep that reasoning durable —
**decisions** (ADRs), **insights** (empirical findings from runs), and a
**review log** (walkthrough sign-off). They ship off; turn on what you want:

```
make enable-meta-process         # all three (or enable-decisions / -insights / -reviews)
make new-decision SLUG=why-duckdb-locally
make new-insight  SLUG=eunomia-gender-skew
```

Each entry is a dated Markdown file you (or your agent) fill in. For a guided
tour of the codebase, just say **"walk me through the framework"** — a bundled
skill runs the walkthrough and tracks where you left off. Full rationale and
formats: [docs/META_process.md](docs/META_process.md). None of this is required
to run experiments.

## Plots and the air-gap

A plot is a binary file you can't line-scrub, so treat it carefully: only ever
plot aggregates (means, distributions, counts), never one mark per person, and
look at any plot before you bring it out of the workbench.

## Troubleshooting

- **"Bad CPU type in executable"** (macOS): an Intel (x86) build of a tool
  such as `git`, `gh` or a JDK, often left in `/usr/local` from a migrated Mac,
  is earlier in your `PATH` than the Apple Silicon one. Check with
  `which -a git` and `file $(which git)`.
- **`make install` says "need Python 3.10+"**: see step 1. Activate a venv or
  pass `PYTHON=python3.12`.
- **`duckdb` fails to compile**: your R is too old for prebuilt packages; see step 2.
- **`make install` skips but a new command is missing** (after a pull that
  changed `pyproject.toml`): `make install FORCE=1`.
