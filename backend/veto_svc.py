"""监护否决。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import current_user, require_roles
from db import audit, connect, row_to_dict, rows_to_list
from policies import assert_proposal_status, assert_queue_status

router = APIRouter(prefix="/api/veto", tags=["veto"])


class VetoIn(BaseModel):
    code: str
    proposal_id: int
    queue_id: int | None = None
    reason: str


@router.get("")
def list_vetoes(user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(conn.execute("SELECT * FROM veto_records ORDER BY id DESC").fetchall())


@router.post("")
def veto(body: VetoIn, user=Depends(require_roles("admin", "guardian"))):
    with connect() as conn:
        prop = conn.execute("SELECT * FROM proposals WHERE id=?", (body.proposal_id,)).fetchone()
        assert_proposal_status(prop, "passed", "queued", "voting")
        if body.queue_id is not None:
            q = conn.execute("SELECT * FROM timelock_queue WHERE id=?", (body.queue_id,)).fetchone()
            assert_queue_status(q, "queued", "ready")
            if q["proposal_id"] != body.proposal_id:
                raise HTTPException(409, "时锁与提案不匹配")
            conn.execute("UPDATE timelock_queue SET status='vetoed' WHERE id=?", (body.queue_id,))
        conn.execute("UPDATE proposals SET status='vetoed' WHERE id=?", (body.proposal_id,))
        conn.execute(
            "INSERT INTO veto_records(code,proposal_id,queue_id,guardian,reason,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (body.code, body.proposal_id, body.queue_id, user["username"], body.reason, time.time()),
        )
        audit(conn, user["username"], "veto.create", body.code, body.reason)
        conn.commit()
        return row_to_dict(conn.execute("SELECT * FROM veto_records WHERE code=?", (body.code,)).fetchone())
