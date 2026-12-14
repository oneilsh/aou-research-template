from pathlib import Path
import pytest
from utilities.cli.new import scaffold


def _tmpl(tmp_path):
    t = tmp_path / "_template"; t.mkdir()
    (t / "README.md").write_text(
        "---\nstatus: pending\ncreated: {date}\n---\n\n# Experiment {date} — {slug}\n")
    (t / "config.yaml").write_text(
        "entrypoint: Rscript experiments/{date}-{slug}/analysis.R\n")
    return t


def test_scaffold_writes_date_slug_folder(tmp_path):
    exp = tmp_path / "experiments"; exp.mkdir()
    out = scaffold("my-run", exp, _tmpl(tmp_path), today="2026-06-19")
    assert out.name == "2026-06-19-my-run"
    readme = (out / "README.md").read_text()
    assert "Experiment 2026-06-19 — my-run" in readme
    assert "created: 2026-06-19" in readme
    cfg = (out / "config.yaml").read_text()
    assert "experiments/2026-06-19-my-run/analysis.R" in cfg


def test_scaffold_refuses_existing(tmp_path):
    exp = tmp_path / "experiments"; exp.mkdir()
    tmpl = _tmpl(tmp_path)
    scaffold("dup", exp, tmpl, today="2026-06-19")
    with pytest.raises(FileExistsError):
        scaffold("dup", exp, tmpl, today="2026-06-19")


def test_scaffold_copies_code_files_verbatim(tmp_path):
    # Only README.md / config.yaml are templated; code with braces copies as-is.
    exp = tmp_path / "experiments"; exp.mkdir()
    t = _tmpl(tmp_path)
    (t / "analysis.R").write_text("f <- function(x) { x }\n")
    out = scaffold("code", exp, t, today="2026-06-19")
    assert (out / "analysis.R").read_text() == "f <- function(x) { x }\n"


def test_real_template_scaffolds_runnable_files(tmp_path):
    root = Path(__file__).resolve().parent.parent.parent
    import yaml
    exp = tmp_path / "experiments"; exp.mkdir()
    out = scaffold("x", exp, root / "experiments" / "_template", today="2026-06-19")
    cfg = yaml.safe_load((out / "config.yaml").read_text())
    for key in ("entrypoint", "sql_file"):
        rel = cfg[key].split()[-1]  # entrypoint is "Rscript <path>"
        assert (tmp_path / rel).exists(), f"{key} points at missing {rel}"
