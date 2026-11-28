"""失败测乙（时锁入队双写案）：时锁页/提案页不得把影子入队当成已排队假绿。

事故回放：提案被手改成 queued、时锁正式零行——页面数据必须亮账实不符，
不得显示为正常排队；正式双写落账后方可为真绿。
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
    dbmod.DB_PATH = ROOT / "data" / "test_feat_tl_enq_fake.db"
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
    code = f"PROP-F-{tag}"
    r = client.post(
        "/api/proposals",
        headers=headers,
        json={
            "code": code,
            "council_id": 1,
            "title": f"假绿识别验证 {tag}",
            "body": "影子入队不得显绿",
            "calldata_digest": f"cd_{tag.lower()}",
        },
    )
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    with dbmod.connect() as conn:
        conn.execute("UPDATE proposals SET status='passed' WHERE id=?", (pid,))
        conn.commit()
    return pid, code


def test_manual_queued_without_queue_row_not_fake_green(client):
    """提案手改 queued、时锁正式零行：提案页与时锁页一律亮账实不符，拒绝假绿。"""
    h = _login(client)
    tag = _tag()
    pid, pcode = _make_passed_proposal(client, h, tag)

    # 事故复现：绕开入队事务，手改提案为 queued（时锁正式零行）
    with dbmod.connect() as conn:
        conn.execute("UPDATE proposals SET status='queued' WHERE id=?", (pid,))
        conn.commit()

    # 时锁队列页数据：该提案零正式行，不得出现任何排队条目
    qrows = client.get("/api/timelock", headers=h).json()
    assert all(r["proposal_id"] != pid for r in qrows)

    # 提案页列表：状态虽是 queued，但必须亮账实不符而非正常排队
    item = next(r for r in client.get("/api/proposals", headers=h).json() if r["id"] == pid)
    assert item["status"] == "queued"
    assert item["enqueue_ledger_ok"] is False
    assert item["queue_code"] is None

    # 提案详情同样须亮账实不符
    detail = client.get(f"/api/proposals/{pid}", headers=h).json()
    assert detail["enqueue_ledger_ok"] is False
    assert detail["queue_code"] is None

    # 跨表对账必须指认这笔缺行
    rec = client.get("/api/audit/enqueue-reconcile", headers=h)
    assert rec.status_code == 200, rec.text
    hits = [m for m in rec.json()["mismatches"] if m.get("proposal_id") == pid]
    assert hits, pcode
    assert hits[0]["kind"] == "proposal_queued_without_queue_row"


def test_formal_enqueue_shows_true_green(client):
    """正式双写落账后：提案页与时锁页双栏一致，方为真绿。"""
    h = _login(client)
    tag = _tag()
    pid, _ = _make_passed_proposal(client, h, tag)
    qcode = f"TL-F-{tag}"

    r = client.post(
        "/api/timelock/enqueue", headers=h, json={"code": qcode, "proposal_id": pid}
    )
    assert r.status_code == 200, r.text

    # 提案页：queued 且带正式队列号，账实相符
    item = next(r for r in client.get("/api/proposals", headers=h).json() if r["id"] == pid)
    assert item["status"] == "queued"
    assert item["enqueue_ledger_ok"] is True
    assert item["queue_code"] == qcode

    # 时锁队列页：队列行须联出提案排队态，双栏一致
    qrow = next(r for r in client.get("/api/timelock", headers=h).json() if r["proposal_id"] == pid)
    assert qrow["code"] == qcode
    assert qrow["proposal_status"] == "queued"
    assert qrow["enqueue_ledger_ok"] is True

    # 对账清洁
    rec = client.get("/api/audit/enqueue-reconcile", headers=h)
    assert rec.status_code == 200, rec.text
    mism = [
        m
        for m in rec.json()["mismatches"]
        if m.get("proposal_id") == pid or m.get("queue_code") == qcode
    ]
    assert mism == []
