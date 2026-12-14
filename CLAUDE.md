# CLAUDE.md

Guidance for an LLM coding agent working in this repo. The human collaborator
runs all code; you never touch raw data.

## The air-gap workflow (read this first)

You and the developer's laptop never see patient-level data. The human is the
only bridge into and out of the secure environment:

1. We edit code here, together.
2. The human pushes to GitHub.
3. The human pulls inside Verily Workbench (the AoU secure environment).
4. The human runs the experiment there, against the real CDR.
5. The human copies ONLY scrubbed, aggregate results back to us.

Your job is to make the safe path the easy path.

## What may cross back

- OK: aggregate counts, summary statistics, effect estimates, p-values, and
  aggregate-only plots (group means/distributions — never one mark per person).
- NOT OK: any row-level / per-person output. It does not cross back at all.
- Hashing an id (`hash_id()` in framework/shared/utilities.R) is only a fallback
  for the rare case a single id must be named — not a license to emit row-level data.
- AoU's dissemination policy forbids showing participant counts of 1–20. Print
  every count through `fmt_count()` (framework/shared/utilities.R), which renders
  those as `<=20`.
- When inspecting per-person data interactively, reduce to an aggregate first
  (e.g. group counts or means) rather than printing raw rows — the scrubber drops
  a `person_id` header line but cannot catch the bare numeric rows beneath a raw
  `print(df)` or `df.show()`.

## Prefer the runner

Run analyses through `make run-exp` (which calls the `run-experiment` console script).
It streams output live but writes only a *scrubbed* copy to
`experiments/<exp>/runs/summary.md` (or `$RUNS_ROOT/<exp>/summary.md` when
`RUNS_ROOT` is set, as it should be in Workbench, where VM disks don't persist).
Each session ends with a count of scrubbed lines; a non-zero count you didn't
expect means some output silently went missing. That scrubbing — `framework/utilities/sanitize.py` — is what
makes the paste-back step trustworthy. If you add output that prints anything
per-person, extend `PATIENT_PATTERNS` there. Experiment `entrypoint` values must
be repo-relative paths (not absolute), since the runner records them verbatim
into the committed `summary.md`. For the same reason, don't print `out_dir` or
other absolute paths from an analysis; print file names only. The runner injects
`out_dir` and `experiment` (the folder name) into each run's config.

## Layout and boundaries

- `framework/utilities/` — pure-Python infrastructure (scrubbing, layered config,
  runner, workspace discovery). Must never import from experiment folders.
- `experiments/<YYYY-MM-DD-slug>/` — each experiment is self-contained: `config.yaml`,
  `README.md`, analysis scripts, and SQL live here. Shared R helpers are in
  `framework/shared/utilities.R`.
- `experiments/_defaults.yaml` — base config merged under every experiment's
  `config.yaml`. See `experiments/_template/` for the scaffold template.
- `data/`, `experiments/*/runs/`, `.env`, `.workspace_env` are gitignored. Never
  commit data or secrets.

## Local vs AoU

The same SQL runs both places via `pick_connection()`: DuckDB over the local
Eunomia fixture (`make setup-data`) on the laptop, BigQuery over the CDR in AoU.
Develop and test locally; the human runs the AoU pass (`make aou-run SLUG=...`).

- BigQuery INT64 arrives as `bit64::integer64` (`pick_connection()` sets
  `bigint = "integer64"`, since R integers overflow to NA past ~2.1e9). Convert with
  `as.numeric()` before modelling; DuckDB returns doubles, so local tests won't
  catch a missing conversion.
- For expensive queries use `cached_query(con, sql, name, experiment = cfg$experiment)`.
  It caches under `CACHE_ROOT` keyed on CDR + SQL; `make cache-list` shows the
  manifest. The cache never crosses the air-gap; prefer caching aggregates.

## Testing

`make test` runs the fast Python unit suite (scrubber, config, runner) with no
data dependency. Add a failing test before implementing (TDD). The R demo is
verified by running it locally against the Eunomia fixture.

## Before you call work done

- `make test` passes.
- No data files, secrets, or large binaries staged (`make lint` runs the hooks).
- Any new per-person output is covered by a `PATIENT_PATTERNS` entry.

## Optional meta-process logs (opt-in)

Three legibility systems are OFF unless enabled; each turns on when its artifact
exists (`make enable-decisions|insights|reviews`, or `make enable-meta-process`
for all). Formats and rationale: GETTING_STARTED.md and docs/META_process.md.

- If `docs/decisions/` exists — record non-obvious architectural choices as ADRs
  (`make new-decision SLUG=<slug>` → `docs/decisions/YYYY-MM-DD-<slug>.md`).
  Supersede by filename; never silently overwrite a past decision.
- If `docs/insights/` exists — record empirical findings from runs
  (`make new-insight SLUG=<slug>`), each with its setting context.
- If `docs/REVIEW_LOG.md` exists — after a substantive walkthrough or refactor,
  prepend a dated, impersonal entry (area reviewed, what shipped, issues caught).
  Guided walkthroughs use the bundled `code-walkthrough` skill.

## Chat rendering

Agent chat here renders as plain text — no LaTeX. Use plain Greek letters and
ASCII math (E[x], sum_k) in chat. New to the repo? See GETTING_STARTED.md; you
can walk the developer through it step by step.
