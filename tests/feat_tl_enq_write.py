"""失败测甲（时锁入队双写案）：通过案入队必须同事务写正式时锁行并改提案 queued。

任一腿写失败则整笔回滚——提案正式不得变 queued，时锁正式零增。
"""
from __future__ import annotations

import os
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
    dbmod.DB_PATH = ROOT / "data" / "test_feat_tl_enq_write.db"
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
    """走 API 起草，再按计票落定口径置为 passed（计票不在本枪，直接落库布置现场）。"""
    code = f"PROP-W-{tag}"
    r = client.post(
        "/api/proposals",
        headers=headers,
        json={
            "code": code,
            "council_id": 1,
            "title": f"入队双写验证 {tag}",
            "body": "通过案入队链路验证",
            "calldata_digest": f"cd_{tag.lower()}",
        },
    )
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    with dbmod.connect() as conn:
        conn.execute("UPDATE proposals SET status='passed' WHERE id=?", (pid,))
        conn.commit()
    return pid, code


def _queue_rows_for(client, headers, pid):
    rows = client.get("/api/timelock", headers=headers).json()
    return [r for r in rows if r["proposal_id"] == pid]


def test_enqueue_double_write_same_transaction(client):
    """通过案入队：正式时锁行与提案 queued 同票落账，漏斗即时可见，账实相符。"""
    h = _login(client)
    tag = _tag()
    pid, _ = _make_passed_proposal(client, h, tag)
    qcode = f"TL-W-{tag}"
    before = client.get("/api/dashboard", headers=h).json()["timelock_queued"]

    r = client.post(
        "/api/timelock/enqueue",
        headers=h,
        json={"code": qcode, "proposal_id": pid, "note": "双写验证"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "queued"
    assert body["proposal_id"] == pid

    # 提案排队态
    prop = client.get(f"/api/proposals/{pid}", headers=h).json()
    assert prop["status"] == "queued"
    # 正式时锁行恰一行，且 ETA 晚于入队时刻
    rows = _queue_rows_for(client, h, pid)
    assert len(rows) == 1
    assert rows[0]["code"] == qcode
    assert rows[0]["status"] == "queued"
    assert rows[0]["eta_at"] > rows[0]["queued_at"]
    # 入队后漏斗须即时可见排队
    after = client.get("/api/dashboard", headers=h).json()["timelock_queued"]
    assert after == before + 1

    # 跨表对账（审计服务）：本提案号与队列号无差额
    rec = client.get("/api/audit/enqueue-reconcile", headers=h)
    assert rec.status_code == 200, rec.text
    mism = [
        m
        for m in rec.json()["mismatches"]
        if m.get("proposal_id") == pid or m.get("queue_code") == qcode
    ]
    assert mism == []

    # 交班双栏（议事会服务）：队列号与提案排队态差额为零
    ledger = client.get("/api/councils/1/enqueue-ledger", headers=h)
    assert ledger.status_code == 200, ledger.text
    data = ledger.json()
    assert pid in {p["proposal_id"] for p in data["proposals"]}
    assert qcode in {q["code"] for q in data["queue_rows"]}
    assert all(m.get("proposal_id") != pid for m in data["missing_queue"])
    assert data["delta"] == 0


def test_enqueue_rolls_back_when_a_leg_fails(client, monkeypatch):
    """故障注入：任一腿写失败则整笔回滚——提案不得变 queued，时锁正式零增。"""
    h = _login(client)
    tag = _tag()
    pid, _ = _make_passed_proposal(client, h, tag)
    qcode = f"TL-W-ROLLBACK-{tag}"

    import timelock_svc

    def boom(*args, **kwargs):
        raise RuntimeError("注入故障：入队事务审计腿写失败")

    monkeypatch.setattr(timelock_svc, "audit", boom)
    r = client.post(
        "/api/timelock/enqueue",
        headers=h,
        json={"code": qcode, "proposal_id": pid},
    )
    assert r.status_code >= 500, r.text

    # 整笔回滚：提案仍是 passed，时锁正式零行
    prop = client.get(f"/api/proposals/{pid}", headers=h).json()
    assert prop["status"] == "passed"
    assert _queue_rows_for(client, h, pid) == []
    # 锁已释放，不留占用
    locks = client.get("/api/locks", headers=h).json()
    assert all(l["resource_key"] != f"timelock-enqueue:{pid}" for l in locks)


def test_enqueue_duplicate_rejected_without_second_row(client):
    """重复入队：409 且不再生第二行正式时锁。"""
    h = _login(client)
    tag = _tag()
    pid, _ = _make_passed_proposal(client, h, tag)
    first = f"TL-W-DUP1-{tag}"
    second = f"TL-W-DUP2-{tag}"

    r1 = client.post(
        "/api/timelock/enqueue", headers=h, json={"code": first, "proposal_id": pid}
    )
    assert r1.status_code == 200, r1.text
    r2 = client.post(
        "/api/timelock/enqueue", headers=h, json={"code": second, "proposal_id": pid}
    )
    assert r2.status_code == 409, r2.text
    rows = _queue_rows_for(client, h, pid)
    assert len(rows) == 1
    assert rows[0]["code"] == first
