"""执行回执。"""
from __future__ import annotations

import hashlib
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import current_user, require_roles
from db import audit, connect, row_to_dict, rows_to_list
from locks import release, try_acquire
from policies import assert_proposal_status, assert_queue_status

router = APIRouter(prefix="/api/execute", tags=["execute"])


class ExecuteIn(BaseModel):
    code: str
    queue_id: int
    note: str = ""


@router.get("/receipts")
def list_receipts(user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(
            conn.execute("SELECT * FROM execution_receipts ORDER BY id DESC").fetchall()
        )


@router.post("")
def execute(body: ExecuteIn, user=Depends(require_roles("admin", "delegate"))):
    key = f"execute:{body.queue_id}"
    with connect() as conn:
        if not try_acquire(conn, key, user["username"], "execute"):
            raise HTTPException(409, "执行争用中")
        try:
            q = conn.execute("SELECT * FROM timelock_queue WHERE id=?", (body.queue_id,)).fetchone()
            assert_queue_status(q, "ready")
            prop = conn.execute("SELECT * FROM proposals WHERE id=?", (q["proposal_id"],)).fetchone()
            assert_proposal_status(prop, "queued")
            if conn.execute(
                "SELECT 1 FROM execution_receipts WHERE proposal_id=? AND status='official'",
                (prop["id"],),
            ).fetchone():
                raise HTTPException(409, "已有正式执行回执")
            # 空桩闸：l1 未接通时禁止写正式回执（与 stubs 501 对齐）
            l1_ready = conn.execute(
                "SELECT 1 FROM audit_logs WHERE action='stub.l1_ready' LIMIT 1"
            ).fetchone()
            if not l1_ready:
                raise HTTPException(501, "l1_rpc 空桩未实现，禁止写正式回执")
            digest = hashlib.sha256(
                f"{prop['calldata_digest']}:{body.code}:{time.time()}".encode()
            ).hexdigest()[:32]
            now = time.time()
            cur = conn.execute(
                "INSERT INTO execution_receipts(code,proposal_id,queue_id,status,tx_digest,executed_by,created_at,note) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (
                    body.code,
                    prop["id"],
                    body.queue_id,
                    "official",
                    digest,
                    user["username"],
                    now,
                    body.note,
                ),
            )
            conn.execute(
                "UPDATE timelock_queue SET status='executed', executed_at=? WHERE id=?",
                (now, body.queue_id),
            )
            conn.execute("UPDATE proposals SET status='executed' WHERE id=?", (prop["id"],))
            audit(conn, user["username"], "execute.official", body.code, digest)
            conn.commit()
            rid = cur.lastrowid
        finally:
            release(conn, key, user["username"])
            conn.commit()
        return row_to_dict(
            conn.execute("SELECT * FROM execution_receipts WHERE id=?", (rid,)).fetchone()
        )
