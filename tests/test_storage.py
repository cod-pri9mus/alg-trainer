import pytest

from storage import Storage, atomic_json, read_json


def record(i):
    return {"id":str(i), "case_id":"case", "session_id":"default", "ms":i,
            "date":"2025-04-01T00:00:00+00:00"}


def test_history_backup_and_invalid_original(tmp_path):
    db = Storage(tmp_path)
    db.commit(history=[record(1)])
    db.commit(history=[record(1), record(2)])
    path = tmp_path / "history.json"
    path.write_text("{invalid", encoding="utf8")
    restored = Storage(tmp_path)
    assert restored.data["history"] == [record(1)]
    assert restored.warnings
    assert len(list((tmp_path / "backups").glob("history.damaged-*"))) == 1


def test_history_without_backup_is_sealed(tmp_path):
    db = Storage(tmp_path)
    path = db.path("history")
    path.write_text("corrupt", encoding="utf8")
    recovered = Storage(tmp_path)
    with pytest.raises(OSError):
        recovered.commit(history=[record(1)])
    assert path.read_text() == "corrupt"


def test_transaction_rolls_forward(tmp_path):
    db = Storage(tmp_path)
    atomic_json(db.journal, {"history":[record(1)],
                             "sessions":[{"id":"default", "name":"Новое имя"}]})
    restored = Storage(tmp_path)
    assert restored.data["sessions"][0]["name"] == "Новое имя"
    assert not restored.journal.exists()
    assert read_json(restored.path("history"))["data"] == [record(1)]


def test_legacy_history(tmp_path):
    atomic_json(tmp_path / "history.json", [record(1)])
    db = Storage(tmp_path)
    assert db.data["history"] == [record(1)]
    db.commit(history=[record(1), record(2)])
    assert read_json(db.path("history"))["version"] == 1

def test_semantically_invalid_settings_are_preserved(tmp_path):
    atomic_json(tmp_path / "settings.json", {"version":1, "data":{"hold_ms":75}})
    db = Storage(tmp_path)
    assert db.data["settings"]["hold_ms"] == 300
    assert db.warnings
    damaged, = (tmp_path / "backups").glob("settings.damaged-*")
    assert read_json(damaged)["data"]["hold_ms"] == 75
