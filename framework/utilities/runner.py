"""Run an experiment folder: merge config, dispatch its entrypoint, capture
*scrubbed* output into the run dir's summary.md.

The run dir is <exp>/runs/ by default. If RUNS_ROOT is set (e.g. a bucket mount
in Verily Workbench, so outputs survive a VM rebuild), it is
$RUNS_ROOT/<experiment-folder>/ instead.

The entrypoint can be any command in any language. The effective config is
written to <run dir>/config.yaml and passed as `--config <path>`; the runner
injects `out_dir` (the run dir) so the entrypoint knows where to write, and
`experiment` (the folder name) so it knows which experiment it belongs to.
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import shlex
from pathlib import Path

import yaml

from .config import effective_config, read_frontmatter
from .sanitize import DROP_PATTERNS, run_subprocess_tee_sanitize

_DIR_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-.+$")


def _experiments(experiments_dir: Path) -> list[Path]:
    out = [p for p in experiments_dir.iterdir() if p.is_dir() and _DIR_RE.match(p.name)]
    out.sort(key=lambda p: p.name)
    return out


def _slug_of(name: str) -> str:
    return name[11:]  # strip the "YYYY-MM-DD-" prefix


def find_by_slug(experiments_dir: Path, slug: str) -> Path:
    exps = _experiments(experiments_dir)
    for p in exps:  # exact full-name match is the escape hatch for cross-date dupes
        if p.name == slug:
            return p
    matches = [p for p in exps if _slug_of(p.name) == slug]
    if not matches:
        raise FileNotFoundError(f"no experiment with slug {slug!r} in {experiments_dir}")
    if len(matches) > 1:
        names = ", ".join(p.name for p in matches)
        raise ValueError(
            f"slug {slug!r} is ambiguous across dates: {names}; "
            f"pass the full folder name instead"
        )
    return matches[0]


def find_next_pending(experiments_dir: Path) -> Path | None:
    for p in _experiments(experiments_dir):
        readme = p / "README.md"
        if not readme.exists():
            continue
        try:
            fm = read_frontmatter(readme)
        except ValueError:
            continue
        if fm.get("status") == "pending":
            return p
    return None


def _utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


_UNSET = object()


def run_dir_for(exp_dir: Path, runs_root: str | Path | None) -> Path:
    """Where a run's outputs go: $RUNS_ROOT/<exp-folder>/ if set, else <exp>/runs/."""
    if runs_root:
        return Path(runs_root).expanduser() / exp_dir.name
    return exp_dir / "runs"


def run_experiment(exp_dir: Path, defaults_path: Path, runs_root=_UNSET) -> int:
    """Run one experiment. `runs_root` defaults to the RUNS_ROOT env var."""
    cfg = effective_config(exp_dir, defaults_path)
    entrypoint = cfg.get("entrypoint")
    if not entrypoint:
        raise ValueError(f"{exp_dir}: effective config missing 'entrypoint'")

    if runs_root is _UNSET:
        runs_root = os.environ.get("RUNS_ROOT") or None
    run_dir = run_dir_for(exp_dir, runs_root)
    run_dir.mkdir(parents=True, exist_ok=True)
    cfg["out_dir"] = str(run_dir)
    cfg["experiment"] = exp_dir.name

    config_path = run_dir / "config.yaml"
    config_path.write_text(yaml.safe_dump(cfg, sort_keys=True))

    summary_path = run_dir / "summary.md"
    with summary_path.open("a") as f:
        f.write(f"\n## Run session — {_utc_now()}\n")
        f.write(f"entrypoint: {entrypoint}\n\n")

    cmd = shlex.split(entrypoint) + ["--config", str(config_path)]
    stats: dict = {}
    rc = run_subprocess_tee_sanitize(cmd, summary_path, DROP_PATTERNS, stats=stats)

    with summary_path.open("a") as f:
        f.write(f"\n{stats['scrubbed']} line(s) scrubbed (matched PATIENT_PATTERNS); "
                f"{stats['noise']} log-noise line(s) dropped.\n")
        f.write(f"\n### Session complete (exit {rc})\n")
    print(f"[run] scrubbed record: {summary_path}")
    return rc
