"""时锁队列。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import current_user, require_roles
from db import audit, connect, row_to_dict
from locks import release, try_acquire
from policies import assert_proposal_status, assert_queue_status

router = APIRouter(prefix="/api/timelock", tags=["timelock"])

_ACTIVE_QUEUE = ("queued", "ready")


class QueueIn(BaseModel):
    code: str
    proposal_id: int
    note: str = ""


def _with_enqueue_ledger(row) -> dict:
    """队列行联出提案排队态：活跃行提案非 queued 即账实不符。"""
    data = row_to_dict(row)
    if data["status"] in _ACTIVE_QUEUE:
        data["enqueue_ledger_ok"] = data.get("proposal_status") == "queued"
    else:
        data["enqueue_ledger_ok"] = True
    return data


def _queue_select() -> str:
    return (
        "SELECT q.*, p.code AS proposal_code, p.status AS proposal_status "
        "FROM timelock_queue q JOIN proposals p ON p.id=q.proposal_id"
    )


def _record_contention(conn, username: str, body: QueueIn, reason: str) -> None:
    # 败方零正式改，只留争用痕；痕迹单独成票，不随回滚消失
    conn.rollback()
    audit(
        conn,
        username,
        "timelock.enqueue.contention",
        body.code,
        f"proposal:{body.proposal_id} 争用落败：{reason}",
    )
    conn.commit()


@router.get("")
def list_queue(user=Depends(current_user)):
    with connect() as conn:
        rows = conn.execute(f"{_queue_select()} ORDER BY q.id DESC").fetchall()
        return [_with_enqueue_ledger(r) for r in rows]


@router.get("/{queue_id}")
def get_queue(queue_id: int, user=Depends(current_user)):
    with connect() as conn:
        row = conn.execute(f"{_queue_select()} WHERE q.id=?", (queue_id,)).fetchone()
        if not row:
            raise HTTPException(404, "时锁条目不存在")
        return _with_enqueue_ledger(row)


@router.post("/enqueue")
def enqueue(body: QueueIn, user=Depends(require_roles("admin", "delegate"))):
    key = f"timelock-enqueue:{body.proposal_id}"
    with connect() as conn:
        if not try_acquire(conn, key, user["username"], "enqueue"):
            _record_contention(conn, user["username"], body, "入队锁被占用")
            raise HTTPException(409, "入队争用中")
        conn.commit()  # 锁行即刻对外可见，互斥生效
        try:
            prop = conn.execute("SELECT * FROM proposals WHERE id=?", (body.proposal_id,)).fetchone()
            if prop is None:
                raise HTTPException(404, "提案不存在")
            if conn.execute(
                "SELECT 1 FROM timelock_queue WHERE proposal_id=? AND status IN ('queued','ready')",
                (body.proposal_id,),
            ).fetchone():
                _record_contention(conn, user["username"], body, "提案已在时锁队列")
                raise HTTPException(409, "入队争用中：提案已在时锁队列")
            assert_proposal_status(prop, "passed")
            if conn.execute("SELECT 1 FROM timelock_queue WHERE code=?", (body.code,)).fetchone():
                raise HTTPException(409, "时锁编号已存在")
            council = conn.execute(
                "SELECT * FROM councils WHERE id=?", (prop["council_id"],)
            ).fetchone()
            now = time.time()
            eta = now + council["timelock_secs"]
            cur = conn.execute(
                "INSERT INTO timelock_queue(code,proposal_id,council_id,status,eta_at,queued_at,note) "
                "VALUES(?,?,?,?,?,?,?)",
                (body.code, body.proposal_id, prop["council_id"], "queued", eta, now, body.note),
            )
            conn.execute("UPDATE proposals SET status='queued' WHERE id=?", (body.proposal_id,))
            audit(conn, user["username"], "timelock.enqueue", body.code, f"eta={eta}")
            # 队列行+提案排队态+审计整票提交；缺一腿则下方回滚，正式零增
            conn.commit()
            qid = cur.lastrowid
        except Exception:
            conn.rollback()
            raise
        finally:
            release(conn, key, user["username"])
            conn.commit()
        return get_queue(qid, user)


@router.post("/{queue_id}/mark-ready")
def mark_ready(queue_id: int, user=Depends(require_roles("admin", "delegate"))):
    with connect() as conn:
        row = conn.execute("SELECT * FROM timelock_queue WHERE id=?", (queue_id,)).fetchone()
        assert_queue_status(row, "queued")
        if time.time() < row["eta_at"]:
            raise HTTPException(409, "时锁未到期")
        conn.execute("UPDATE timelock_queue SET status='ready' WHERE id=?", (queue_id,))
        audit(conn, user["username"], "timelock.ready", row["code"], "到期可执行")
        conn.commit()
        return get_queue(queue_id, user)


@router.post("/{queue_id}/cancel")
def cancel_queue(queue_id: int, user=Depends(require_roles("admin", "guardian"))):
    with connect() as conn:
        row = conn.execute("SELECT * FROM timelock_queue WHERE id=?", (queue_id,)).fetchone()
        assert_queue_status(row, "queued", "ready")
        conn.execute("UPDATE timelock_queue SET status='cancelled' WHERE id=?", (queue_id,))
        conn.execute(
            "UPDATE proposals SET status='cancelled' WHERE id=? AND status='queued'",
            (row["proposal_id"],),
        )
        audit(conn, user["username"], "timelock.cancel", row["code"], "取消时锁")
        conn.commit()
        return get_queue(queue_id, user)
