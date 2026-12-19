import os

import httpx


def test_wrong_password():
    r = httpx.post(
        os.getenv("BASE_URL", "http://localhost:8000/api/v1") + "/auth/token",
        json={"username": "alice", "password": "wrong"},
    )
    assert r.status_code == 401
    assert r.json()["error"]["request_id"]
