from utilities.workspace import discover, render_env


def fake_wb(*args):
    if args[:2] == ("workspace", "describe"):
        return {"googleProjectId": "proj-123"}
    if args[:2] == ("resource", "list"):
        return [
            {"resourceType": "GCS_BUCKET", "id": "workspace-bucket", "bucketName": "wb-main"},
            {"resourceType": "GCS_BUCKET", "id": "temporary-workspace-bucket", "bucketName": "wb-tmp"},
            {"resourceType": "BQ_DATASET", "projectId": "cdr-proj", "datasetId": "R2024"},
        ]
    raise AssertionError(args)


def test_discover_maps_resources():
    out = discover(wb=fake_wb)
    assert out["GOOGLE_CLOUD_PROJECT"] == "proj-123"
    assert out["WORKSPACE_CDR"] == "cdr-proj.R2024"
    assert out["WORKSPACE_BUCKET"] == "gs://wb-main"
    assert out["WORKSPACE_TEMP_BUCKET"] == "gs://wb-tmp"


def test_render_env_is_sourceable():
    text = render_env({"GOOGLE_CLOUD_PROJECT": "p", "WORKSPACE_CDR": "a.b"})
    assert "export GOOGLE_CLOUD_PROJECT='p'" in text
    assert "export WORKSPACE_CDR='a.b'" in text


def _wb_with(datasets):
    def wb(*args):
        if args[:2] == ("workspace", "describe"):
            return {"googleProjectId": "proj-123"}
        if args[:2] == ("resource", "list"):
            return [{"resourceType": "BQ_DATASET", "projectId": p, "datasetId": d}
                    for p, d in datasets]
        raise AssertionError(args)
    return wb


def test_discover_prefers_cdr_named_dataset_among_several():
    out = discover(wb=_wb_with([
        ("ext-proj", "prep_wearables"),
        ("cdr-proj", "C2024Q3R5"),
        ("cdr-proj", "HealthKit_2024"),
    ]))
    assert out["WORKSPACE_CDR"] == "cdr-proj.C2024Q3R5"


def test_discover_refuses_to_guess_when_ambiguous():
    out = discover(wb=_wb_with([("a", "foo"), ("b", "bar")]))
    assert "WORKSPACE_CDR" not in out
    assert out["_cdr_candidates"] == ["a.foo", "b.bar"]


def test_discover_refuses_two_cdr_named_datasets():
    out = discover(wb=_wb_with([("a", "C2024Q3R5"), ("a", "C2022Q4R13")]))
    assert "WORKSPACE_CDR" not in out


def test_main_fails_listing_candidates(tmp_path, monkeypatch, capsys):
    import utilities.workspace as ws
    monkeypatch.setattr(ws, "_wb", _wb_with([("a", "foo"), ("b", "bar")]))
    rc = ws.main(["--out", str(tmp_path / "env")])
    assert rc == 1
    err = capsys.readouterr().err
    assert "a.foo" in err and "b.bar" in err and "CDR=" in err
    assert not (tmp_path / "env").exists()


def test_main_records_runs_and_cache_roots(tmp_path, monkeypatch):
    import utilities.workspace as ws
    monkeypatch.setattr(ws, "_wb", _wb_with([("a", "C2024Q3R5")]))
    env = tmp_path / "env"
    rc = ws.main(["--out", str(env), "--runs-root", "/mnt/b/runs",
                  "--cache-root", "/mnt/b/cache"])
    assert rc == 0
    text = env.read_text()
    assert "export RUNS_ROOT='/mnt/b/runs'" in text
    assert "export CACHE_ROOT='/mnt/b/cache'" in text
