from utilities.cache import main


def test_cache_list_empty(tmp_path, capsys):
    assert main(["--cache-root", str(tmp_path / "none")]) == 0
    assert "No cache manifest" in capsys.readouterr().out


def test_cache_list_prints_manifest(tmp_path, capsys):
    (tmp_path / "manifest.csv").write_text(
        "name,key,backend,cdr,experiment,created_utc,rows,query_seconds,file\n"
        "steps,abc123def456,bigquery,a.C2024Q3R5,2026-06-19-demo,"
        "2026-12-01 10:00:00 UTC,1200,3.2,steps_abc123def456.csv\n"
    )
    assert main(["--cache-root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "steps" in out and "abc123def456" in out and "2026-06-19-demo" in out
    assert out.splitlines()[0].split()[0] == "name"
