from fastapi.testclient import TestClient
from backend.app.main import app, sessions


def client():
    c = TestClient(app, headers={"X-Privacy": "1"})
    assert c.post("/api/v1/sessions").status_code == 200
    return c


def test_import():
    a, b = client(), client()
    path = "/api/v1/documents"
    assert a.post(path + "/text", json={"text": "été"}).json()["text"] == "été"
    assert (
        a.post(path, files={"file": ("x.txt", b"abc", "text/plain")}).json()["text"]
        == "abc"
    )
    assert b.get(path + "/current").json() is None
    assert a.get(path + "/current").headers["cache-control"] == "no-store"
    assert (
        a.post(path + "/text", headers={"origin": "https://example.org"}).status_code
        == 403
    )
    sessions[a.cookies["cp"]].touched -= 3600
    assert a.get(path + "/current").status_code == 401
    b.delete("/api/v1/sessions/current")
    assert b.get(path + "/current").status_code == 401
