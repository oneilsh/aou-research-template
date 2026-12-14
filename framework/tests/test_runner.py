import sys
import pytest
from pathlib import Path
from utilities.runner import find_by_slug, find_next_pending, run_experiment


def _mk(exp_root, name, status):
    d = exp_root / name; d.mkdir()
    (d / "README.md").write_text(f"---\nstatus: {status}\n---\n")
    return d


def test_find_by_slug_and_next(tmp_path):
    exp = tmp_path / "experiments"; exp.mkdir()
    _mk(exp, "2026-06-19-a", "done"); _mk(exp, "2026-06-20-b", "pending")
    assert find_by_slug(exp, "a").name == "2026-06-19-a"
    assert find_next_pending(exp).name == "2026-06-20-b"


def test_find_by_slug_missing(tmp_path):
    exp = tmp_path / "experiments"; exp.mkdir()
    _mk(exp, "2026-06-19-a", "done")
    with pytest.raises(FileNotFoundError):
        find_by_slug(exp, "nope")


def test_find_by_slug_ambiguous_across_dates(tmp_path):
    exp = tmp_path / "experiments"; exp.mkdir()
    _mk(exp, "2026-06-19-a", "done"); _mk(exp, "2026-07-01-a", "pending")
    with pytest.raises(ValueError):
        find_by_slug(exp, "a")
    # the full folder name is the escape hatch
    assert find_by_slug(exp, "2026-07-01-a").name == "2026-07-01-a"


def test_run_experiment_scrubs_and_records(tmp_path):
    exp = tmp_path / "experiments"; exp.mkdir()
    d = _mk(exp, "2026-06-19-demo", "pending")
    defaults = tmp_path / "_defaults.yaml"; defaults.write_text("seed: 1\n")
    stub = tmp_path / "stub.py"
    stub.write_text(
        "import sys\n"
        "assert '--config' in sys.argv\n"
        "print('person_id = 7')\n"
        "print('[demo] mean = 3.14')\n"
    )
    (d / "config.yaml").write_text(f"entrypoint: {sys.executable} {stub}\n")
    rc = run_experiment(d, defaults)
    assert rc == 0
    summary = (d / "runs" / "summary.md").read_text()
    assert "mean = 3.14" in summary
    assert "person_id" not in summary
    assert "Session complete (exit 0)" in summary
    assert (d / "runs" / "config.yaml").exists()


def _stub_exp(tmp_path, body):
    exp = tmp_path / "experiments"; exp.mkdir()
    d = _mk(exp, "2026-06-19-demo", "pending")
    defaults = tmp_path / "_defaults.yaml"; defaults.write_text("seed: 1\n")
    stub = tmp_path / "stub.py"; stub.write_text(body)
    (d / "config.yaml").write_text(f"entrypoint: {sys.executable} {stub}\n")
    return d, defaults


def test_run_experiment_injects_experiment_name(tmp_path):
    import yaml
    d, defaults = _stub_exp(tmp_path, "print('ok')\n")
    run_experiment(d, defaults, runs_root=None)
    cfg = yaml.safe_load((d / "runs" / "config.yaml").read_text())
    assert cfg["experiment"] == "2026-06-19-demo"


def test_runs_root_redirects_outputs(tmp_path, monkeypatch):
    import yaml
    d, defaults = _stub_exp(tmp_path, "print('[demo] mean = 1')\n")
    bucket = tmp_path / "bucket" / "runs"  # need not exist yet
    monkeypatch.setenv("RUNS_ROOT", str(bucket))
    assert run_experiment(d, defaults) == 0
    out = bucket / "2026-06-19-demo"
    assert "mean = 1" in (out / "summary.md").read_text()
    cfg = yaml.safe_load((out / "config.yaml").read_text())
    assert cfg["out_dir"] == str(out)
    assert not (d / "runs").exists()


def test_runs_root_unset_keeps_local_runs(tmp_path, monkeypatch):
    monkeypatch.delenv("RUNS_ROOT", raising=False)
    d, defaults = _stub_exp(tmp_path, "print('ok')\n")
    run_experiment(d, defaults)
    assert (d / "runs" / "summary.md").exists()


def test_summary_reports_scrubbed_line_count(tmp_path, monkeypatch):
    monkeypatch.delenv("RUNS_ROOT", raising=False)
    d, defaults = _stub_exp(
        tmp_path,
        "print('columns: person_id, date, steps')\n"
        "print('person_id = 7')\n"
        "print('[demo] mean = 3.14')\n",
    )
    run_experiment(d, defaults)
    summary = (d / "runs" / "summary.md").read_text()
    assert "2 line(s) scrubbed" in summary
    assert "person_id" not in summary
