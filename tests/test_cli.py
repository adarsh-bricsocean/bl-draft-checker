import json

from bl_draft_checker.cli import main

SOURCE = {
    "shipper": "Acme Exports Pvt Ltd, Mumbai, India",
    "seal_number": "SL123456",
    "packages": 250,
    "gross_weight_kg": 1250.5,
}


def write_json(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_cli_exit_zero_when_only_cosmetic(tmp_path, capsys):
    draft = dict(SOURCE, shipper="ACME EXPORTS PVT. LTD., MUMBAI, INDIA")
    code = main(
        [
            write_json(tmp_path, "draft.json", draft),
            write_json(tmp_path, "source.json", SOURCE),
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "1 cosmetic" in out
    assert out.strip().endswith("Result: OK")


def test_cli_exit_nonzero_on_material_mismatch(tmp_path, capsys):
    draft = dict(SOURCE, seal_number="SL123465")
    code = main(
        [
            write_json(tmp_path, "draft.json", draft),
            write_json(tmp_path, "source.json", SOURCE),
        ]
    )
    assert code == 1
    out = capsys.readouterr().out
    assert "MATERIAL Seal:" in out
    assert out.strip().endswith("Result: MATERIAL MISMATCHES FOUND")


def test_cli_json_output(tmp_path, capsys):
    draft = dict(SOURCE, packages=249)
    code = main(
        [
            write_json(tmp_path, "draft.json", draft),
            write_json(tmp_path, "source.json", SOURCE),
            "--json",
        ]
    )
    assert code == 1
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is False
    assert data["summary"]["material"] == 1
    assert data["mismatches"][0]["field"] == "packages"


def test_cli_missing_file_is_exit_two(tmp_path, capsys):
    code = main(
        [str(tmp_path / "nope.json"), write_json(tmp_path, "s.json", SOURCE)]
    )
    assert code == 2
    assert "cannot read" in capsys.readouterr().err


def test_cli_invalid_json_is_exit_two(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    code = main([str(bad), write_json(tmp_path, "s.json", SOURCE)])
    assert code == 2
    assert "not valid JSON" in capsys.readouterr().err


def test_cli_non_object_json_is_exit_two(tmp_path, capsys):
    code = main(
        [
            write_json(tmp_path, "draft.json", ["shipper"]),
            write_json(tmp_path, "source.json", SOURCE),
        ]
    )
    assert code == 2
    assert "must contain a JSON object" in capsys.readouterr().err
