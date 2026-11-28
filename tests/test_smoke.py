"""冒烟：登录、健康检查、主链路。"""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "backend"))

# 使用独立测试库
import db as dbmod

dbmod.DB_PATH = ROOT / "data" / "test_app.db"
if dbmod.DB_PATH.exists():
    dbmod.DB_PATH.unlink()

from app import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    dbmod.init_db()
    with TestClient(app) as c:
        yield c


def _login(client, username="admin", password="admin123"):
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["domain"] == "其它垂类行业"
    assert "治理" in body["sub_direction"]
    assert body["councils"] >= 1


def test_login_and_dashboard(client):
    h = _login(client)
    r = client.get("/api/dashboard", headers=h)
    assert r.status_code == 200
    assert r.json()["product"] == "议决时锁台"


def test_snapshot_freeze_and_publish_flow(client):
    h = _login(client)
    code = f"SNAP-T-{int(time.time())}"
    r = client.post(
        "/api/snapshots",
        headers=h,
        json={"code": code, "council_id": 1, "block_label": "b-test", "note": "t"},
    )
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    r = client.post(f"/api/snapshots/{sid}/freeze", headers=h)
    assert r.status_code == 200
    assert r.json()["status"] == "frozen"

    pcode = f"PROP-T-{int(time.time())}"
    r = client.post(
        "/api/proposals",
        headers=h,
        json={
            "code": pcode,
            "council_id": 1,
            "title": "测试提案",
            "body": "用于冒烟",
            "calldata_digest": "cd_test",
        },
    )
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    r = client.post(
        f"/api/proposals/{pid}/publish",
        headers=h,
        json={"snapshot_id": sid, "voting_secs": 60},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "voting"


def test_cast_ballot_uses_snapshot_power(client):
    h = _login(client)
    # proposal 1 is voting with snapshot 1
    code = f"BAL-T-{int(time.time())}"
    r = client.post(
        "/api/ballots",
        headers=h,
        json={
            "code": code,
            "proposal_id": 1,
            "voter": "0xBBB2",
            "choice": "yes",
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["power"] == 800


def test_stubs_501(client):
    r = client.post("/api/stubs/l1_rpc/call")
    assert r.status_code == 501
    r = client.post("/api/stubs/snapshot_oracle/pull")
    assert r.status_code == 501
