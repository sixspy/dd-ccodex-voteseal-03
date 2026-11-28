"""关键路径：委托、时锁入队、否决。"""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "backend"))

import db as dbmod

# 复用 smoke 已可能创建的库；若无则初始化
dbmod.DB_PATH = ROOT / "data" / "test_paths.db"
if dbmod.DB_PATH.exists():
    dbmod.DB_PATH.unlink()

from app import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    dbmod.init_db()
    with TestClient(app) as c:
        yield c


def auth(client, user="admin", password="admin123"):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_delegation_transfer(client):
    h = auth(client)
    code = f"DLG-T-{int(time.time())}"
    r = client.post(
        "/api/power/delegations",
        headers=h,
        json={
            "code": code,
            "from_address": "0xDDD4",
            "to_address": "0xCCC3",
            "amount": 50,
        },
    )
    assert r.status_code == 200, r.text
    r2 = client.post(f"/api/power/delegations/{code}/revoke", headers=h)
    assert r2.status_code == 200
    assert r2.json()["status"] == "revoked"


def test_enqueue_passed_proposal(client):
    h = auth(client)
    # PROP-PASSED id=2
    code = f"TL-T-{int(time.time())}"
    r = client.post(
        "/api/timelock/enqueue",
        headers=h,
        json={"code": code, "proposal_id": 2, "note": "path"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "queued"
    body = client.get("/api/proposals/2", headers=h).json()
    assert body["status"] == "queued"


def test_guardian_veto(client):
    h = auth(client, "guardian", "guardian123")
    # create a passed proposal path via admin first
    ha = auth(client)
    snap = client.post(
        "/api/snapshots",
        headers=ha,
        json={"code": f"SNAP-V-{int(time.time())}", "council_id": 1, "block_label": "vb"},
    ).json()
    client.post(f"/api/snapshots/{snap['id']}/freeze", headers=ha)
    prop = client.post(
        "/api/proposals",
        headers=ha,
        json={
            "code": f"PROP-V-{int(time.time())}",
            "council_id": 1,
            "title": "待否决",
            "body": "x",
            "calldata_digest": "cd_v",
        },
    ).json()
    # force status to passed via tally shortcut: publish then manually not needed —
    # use veto on voting proposal which policies allow
    client.post(
        f"/api/proposals/{prop['id']}/publish",
        headers=ha,
        json={"snapshot_id": snap["id"], "voting_secs": 60},
    )
    r = client.post(
        "/api/veto",
        headers=h,
        json={
            "code": f"VETO-{int(time.time())}",
            "proposal_id": prop["id"],
            "reason": "风险过高",
        },
    )
    assert r.status_code == 200, r.text
    assert client.get(f"/api/proposals/{prop['id']}", headers=ha).json()["status"] == "vetoed"
