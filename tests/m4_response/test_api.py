# module 4: the REST API

import importlib

from fastapi.testclient import TestClient


def test_api_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_PROVIDER", "heuristic")
    monkeypatch.setenv("STATE_BACKEND", "memory")
    monkeypatch.setenv("USE_LLM_RESPONSES", "false")
    import visa_assistant.m4_response.api as api
    importlib.reload(api)
    c = TestClient(api.app)
    assert c.get("/health").json()["status"] == "ok"
    body = c.post("/chat", json={"session_id": "t", "message": "Indian tourist going to Japan"}).json()
    assert body["action"] == "PRESENT_CHECKLIST" and body["slots"]["destination"] == "Japan"
    assert c.post("/chat", json={"session_id": "t", "message": "yes"}).json()["saved_checklist_id"].startswith("CHK-")
    assert c.post("/chat", json={"session_id": "", "message": "x"}).status_code == 422
