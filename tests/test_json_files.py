import copy
import json

import pytest

from cli_interface import (
    SAMPLE_PATH,
    clean_path,
    default_filename,
    load_decision_json,
    save_decision_json,
)
from engine.engine import run_engine


DECISION = {
    "topic": "Pick a laptop",
    "criteria": [
        {"name": "price", "type": "numeric", "goal": "cost",
         "constraints": [{"operator": "<=", "value": 1500}]},
        {"name": "ssd", "type": "boolean"},
    ],
    "options": [
        {"name": "A", "values": {"price": 1000, "ssd": True}},
        {"name": "B", "values": {"price": 800, "ssd": False}},
        {"name": "C", "values": {"price": 2000, "ssd": True}},
    ],
    "constraints": [{"criterion": "price", "operator": ">=", "value": 500}],
}


def ranking(data):
    return [(r["name"], r["final_score"]) for r in run_engine(data)["ranked"]]


def test_run_engine_does_not_mutate_input():
    data = copy.deepcopy(DECISION)
    run_engine(data)
    assert data == DECISION


def test_save_then_load_round_trip(tmp_path):
    path = tmp_path / "laptop.json"
    data = copy.deepcopy(DECISION)

    before = ranking(data)
    save_decision_json(data, str(path))
    loaded = load_decision_json(str(path))

    assert loaded == DECISION
    assert ranking(loaded) == before


def test_saved_file_has_no_duplicated_constraints_after_a_run(tmp_path):
    path = tmp_path / "after_run.json"
    data = copy.deepcopy(DECISION)
    run_engine(data)
    save_decision_json(data, str(path))

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["criteria"][0]["constraints"] == [{"operator": "<=", "value": 1500}]
    assert saved["constraints"] == DECISION["constraints"]


def test_save_creates_missing_folder(tmp_path):
    path = tmp_path / "nested" / "dir" / "d.json"
    save_decision_json(copy.deepcopy(DECISION), str(path))
    assert path.exists()


def test_sample_input_loads_and_runs():
    data = load_decision_json(SAMPLE_PATH)
    assert ranking(data)[0][0] == "AWS"


def test_web_style_export_loads(tmp_path):
    # Shape produced by the web demo: required flags and top-level constraints.
    web_export = {
        "criteria": [
            {"name": "cost", "type": "numeric", "required": False, "goal": "cost"},
            {"name": "eu", "type": "boolean", "required": True},
        ],
        "options": [
            {"name": "X", "values": {"cost": 10, "eu": True}},
            {"name": "Y", "values": {"cost": 5, "eu": False}},
        ],
        "constraints": [{"criterion": "eu", "operator": "==", "value": True}],
        "topic": "Hosting",
    }
    path = tmp_path / "hosting.json"
    path.write_text(json.dumps(web_export), encoding="utf-8")
    assert [n for n, _ in ranking(load_decision_json(str(path)))] == ["X"]


@pytest.mark.parametrize("content, message", [
    ("{ not json", "Not valid JSON"),
    ("[1, 2, 3]", "expected a JSON object"),
])
def test_bad_files_rejected(tmp_path, content, message):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_decision_json(str(path))


def test_missing_file_rejected(tmp_path):
    with pytest.raises(ValueError, match="File not found"):
        load_decision_json(str(tmp_path / "nope.json"))


def test_utf8_bom_file_loads(tmp_path):
    # Windows Notepad / PowerShell can save JSON with a byte-order mark.
    path = tmp_path / "bom.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps(DECISION).encode("utf-8"))
    assert load_decision_json(str(path))["topic"] == "Pick a laptop"


def test_clean_path_strips_quotes():
    assert clean_path('  "C:\\My Files\\d.json"  ') == "C:\\My Files\\d.json"
    assert clean_path("'d.json'") == "d.json"


def test_default_filename():
    assert default_filename("Choosing a cloud provider") == "choosing-a-cloud-provider.json"
    assert default_filename("  ") == "decision.json"
    assert default_filename(None) == "decision.json"
