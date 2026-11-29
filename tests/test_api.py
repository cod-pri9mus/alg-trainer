import re
import shutil
from threading import Event
from uuid import uuid4

import pytest

from app import create_app
from storage import DATA, Storage


@pytest.fixture
def local(tmp_path):
    shutil.copy(DATA / "algorithms.json", tmp_path)
    stopped = Event()
    app = create_app(tmp_path, stop=stopped.set)
    client = app.test_client()
    token = re.search(r'name="local-token" content="([^"]+)"', client.get("/").text)[1]
    headers = {"Origin":"http://localhost", "X-Local-Token":token, "X-Training-Tab":str(uuid4())}
    return client, headers, tmp_path, stopped


def test_shutdown_and_two_tabs(local):
    client, headers, _, stopped = local
    assert client.get("/", headers={"Host":"other.net"}).status_code == 403
    assert client.post("/shutdown").status_code == 403
    assert client.post("/shutdown", headers={**headers,"Origin":"https://other.net"}).status_code == 403
    assert client.post("/shutdown", headers=headers).status_code == 409
    assert client.post("/api/training/claim", headers=headers).status_code == 200
    second = {**headers, "X-Training-Tab":str(uuid4())}
    assert client.post("/api/training/claim", headers=second).status_code == 409
    assert client.post("/api/training/claim", headers=second, json={"takeover":True}).status_code == 200
    assert client.post("/shutdown", headers=headers).status_code == 409
    response = client.post("/shutdown", headers=second)
    assert response.status_code == 200
    response.close()
    assert stopped.wait(1)


def test_attempt_retry_and_session_scope(local, monkeypatch):
    client, headers, path, _ = local
    client.post("/api/training/claim", headers=headers)
    current = client.post("/api/training/next", headers=headers).json["current"]
    body = {"id":str(uuid4()), "task":current["id"], "ms":840}
    original = Storage.commit
    def failed(*args, **kwargs):
        raise OSError("test write failure")
    monkeypatch.setattr(Storage, "commit", failed)
    assert client.post("/api/attempts", headers=headers, json=body).status_code == 503
    assert client.post("/api/training/next", headers=headers).json["current"] == current
    monkeypatch.setattr(Storage, "commit", original)
    first = client.post("/api/attempts", headers=headers, json=body).json
    repeated = client.post("/api/attempts", headers=headers, json=body).json
    assert first == repeated
    assert first["stats"]["count"] == 1
    assert first["current"]["id"] != current["id"]
    assert Storage(path).data["history"][0]["scramble"] == current["scramble"]
    client.post("/api/sessions", headers=headers, json={"name":"Вторая"})
    assert client.get("/api/attempts").json["stats"]["count"] == 0
    assert client.get("/api/statistics?session=all").json["summary"]["count"] == 1


def test_pool_and_unexpected_input(local):
    client, headers, _, _ = local
    client.post("/api/training/claim", headers=headers)
    assert client.put("/api/settings", headers=headers, json={"hold_ms":True}).status_code == 400
    assert client.put("/api/settings", headers=headers, json={"selected":[{}]}).status_code == 400
    assert client.put("/api/settings", headers=headers, json={"selected":[]}).status_code == 200
    assert client.post("/api/training/next", headers=headers).json["current"] is None
