import importlib
import sys

from fastapi.testclient import TestClient


def test_fallback_reports_the_startup_error(monkeypatch):
    import app.main

    def boom():
        raise ValueError("bad configuration")

    monkeypatch.setattr(app.main, "create_app", boom)
    sys.modules.pop("api.index", None)
    module = importlib.import_module("api.index")
    response = TestClient(module.app).get("/api/health")
    assert response.status_code == 503
    assert response.json()["error"] == "ValueError: bad configuration"
    sys.modules.pop("api.index", None)
