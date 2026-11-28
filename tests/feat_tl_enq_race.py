"""争用失败测（时锁入队双写案）：双会话抢「时锁入队互斥」，无锁双成即事故。

两名操作者并发双请求压锁（race_tl_enqueue）：恰一成一败，
败方零正式改、只留争用痕；锁必释放；交班双栏差额为零。
"""
from __future__ import annotations

import os
import threading
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "backend"))

import db as dbmod  # noqa: E402

from app import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    dbmod.DB_PATH = ROOT / "data" / "test_feat_tl_enq_race.db"
    if dbmod.DB_PATH.exists():
        dbmod.DB_PATH.unlink()
    dbmod.init_db()
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def _login(client, username="admin", password="admin123"):
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _tag() -> str:
    return uuid.uuid4().hex[:8].upper()


def _make_passed_proposal(client, headers, tag):
    code = f"PROP-R-{tag}"
    r = client.post(
        "/api/proposals",
        headers=headers,
        json={
            "code": code,
            "council_id": 1,
            "title": f"入队争用验证 {tag}",
            "body": "双会话抢锁压测",
            "calldata_digest": f"cd_{tag.lower()}",
        },
    )
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    with dbmod.connect() as conn:
        conn.execute("UPDATE proposals SET status='passed' WHERE id=?", (pid,))
        conn.commit()
    return pid, code


def race_tl_enqueue(proposal_id, code_a, code_b):
    """并发双请求压锁：两名操作者（admin / delegate）同刻抢同一提案的时锁入队。"""
    barrier = threading.Barrier(2)
    results = []

    def shoot(username, password, code):
        c = TestClient(app, raise_server_exceptions=False)
        r = c.post("/api/auth/login", json={"username": username, "password": password})
        h = {"Authorization": f"Bearer {r.json()['token']}"}
        barrier.wait(timeout=10)
        resp = c.post(
            "/api/timelock/enqueue",
            headers=h,
            json={"code": code, "proposal_id": proposal_id, "note": "争用压测"},
        )
        results.append(
            {"user": username, "code": code, "status": resp.status_code, "body": resp.json()}
        )

    t1 = threading.Thread(target=shoot, args=("admin", "admin123", code_a))
    t2 = threading.Thread(target=shoot, args=("delegate", "delegate123", code_b))
    t1.start()
    t2.start()
    t1.join(30)
    t2.join(30)
    assert len(results) == 2, "两个争用请求都必须有回音"
    return results


def test_race_tl_enqueue(client):
    """双会话抢「时锁入队互斥」：恰一成一败，败方零正式改、只留争用痕。"""
    h = _login(client)
    tag = _tag()
    pid, _ = _make_passed_proposal(client, h, tag)
    code_a = f"TL-RACE-A-{tag}"
    code_b = f"TL-RACE-B-{tag}"

    results = race_tl_enqueue(pid, code_a, code_b)

    # 恰一成一败：不得无锁双成，也不得双双落空
    statuses = sorted(r["status"] for r in results)
    assert statuses == [200, 409], results
    winner = next(r for r in results if r["status"] == 200)
    loser = next(r for r in results if r["status"] != 200)
    assert "争用" in str(loser["body"].get("detail", "")), loser

    # 败方零正式改：正式时锁恰一行且为胜方编号，提案恰 queued 一次
    rows = [
        r
        for r in client.get("/api/timelock", headers=h).json()
        if r["proposal_id"] == pid
    ]
    assert len(rows) == 1
    assert rows[0]["code"] == winner["code"]
    assert rows[0]["status"] == "queued"
    prop = client.get(f"/api/proposals/{pid}", headers=h).json()
    assert prop["status"] == "queued"

    # 败方只留争用痕：恰一条 contention 审计，且出自败方
    audits = client.get("/api/audit?limit=500", headers=h).json()
    traces = [
        a
        for a in audits
        if a["action"] == "timelock.enqueue.contention" and f"proposal:{pid}" in a["detail"]
    ]
    assert len(traces) == 1, audits
    assert traces[0]["actor"] == loser["user"]

    # 锁必释放，不留占用
    locks = client.get("/api/locks", headers=h).json()
    assert all(l["resource_key"] != f"timelock-enqueue:{pid}" for l in locks)

    # 交班双栏：队列号与提案排队态差额为零
    ledger = client.get("/api/councils/1/enqueue-ledger", headers=h)
    assert ledger.status_code == 200, ledger.text
    data = ledger.json()
    assert pid in {p["proposal_id"] for p in data["proposals"]}
    assert winner["code"] in {q["code"] for q in data["queue_rows"]}
    assert data["delta"] == 0
