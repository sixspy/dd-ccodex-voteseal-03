"""提案生命周期。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import current_user, require_roles
from db import audit, connect, row_to_dict, rows_to_list
from policies import assert_council_active, assert_proposal_status, assert_snapshot_status, quorum_ok

router = APIRouter(prefix="/api/proposals", tags=["proposals"])


class ProposalIn(BaseModel):
    code: str
    council_id: int
    title: str
    body: str
    calldata_digest: str
    note: str = ""


class PublishIn(BaseModel):
    snapshot_id: int
    voting_secs: int = Field(ge=60, default=3600)


def _with_enqueue_ledger(row) -> dict:
    """提案联出活跃时锁行：queued 与正式队列行互为账实，缺一即不符。"""
    data = row_to_dict(row)
    has_row = data.get("queue_code") is not None
    is_queued = data["status"] == "queued"
    data["enqueue_ledger_ok"] = is_queued == has_row
    return data


_PROPOSAL_SELECT = (
    "SELECT p.*, q.code AS queue_code, q.status AS queue_status FROM proposals p "
    "LEFT JOIN timelock_queue q ON q.proposal_id=p.id AND q.status IN ('queued','ready')"
)


@router.get("")
def list_proposals(user=Depends(current_user)):
    with connect() as conn:
        rows = conn.execute(f"{_PROPOSAL_SELECT} ORDER BY p.id DESC").fetchall()
        return [_with_enqueue_ledger(r) for r in rows]


@router.get("/{proposal_id}")
def get_proposal(proposal_id: int, user=Depends(current_user)):
    with connect() as conn:
        row = conn.execute(f"{_PROPOSAL_SELECT} WHERE p.id=?", (proposal_id,)).fetchone()
        if not row:
            raise HTTPException(404, "提案不存在")
        data = _with_enqueue_ledger(row)
        data["ballots"] = rows_to_list(
            conn.execute(
                "SELECT * FROM ballots WHERE proposal_id=? ORDER BY id", (proposal_id,)
            ).fetchall()
        )
        return data


@router.post("")
def create_proposal(body: ProposalIn, user=Depends(require_roles("admin", "delegate"))):
    with connect() as conn:
        council = conn.execute("SELECT * FROM councils WHERE id=?", (body.council_id,)).fetchone()
        assert_council_active(council)
        if conn.execute("SELECT 1 FROM proposals WHERE code=?", (body.code,)).fetchone():
            raise HTTPException(409, "提案编号已存在")
        cur = conn.execute(
            "INSERT INTO proposals(code,council_id,snapshot_id,title,body,calldata_digest,status,author,created_at,note) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                body.code,
                body.council_id,
                None,
                body.title,
                body.body,
                body.calldata_digest,
                "draft",
                user["username"],
                time.time(),
                body.note,
            ),
        )
        audit(conn, user["username"], "proposal.create", body.code, body.title)
        conn.commit()
        return get_proposal(cur.lastrowid, user)


@router.post("/{proposal_id}/publish")
def publish_proposal(proposal_id: int, body: PublishIn, user=Depends(require_roles("admin", "delegate"))):
    with connect() as conn:
        prop = conn.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
        assert_proposal_status(prop, "draft")
        council = conn.execute("SELECT * FROM councils WHERE id=?", (prop["council_id"],)).fetchone()
        assert_council_active(council)
        snap = conn.execute("SELECT * FROM power_snapshots WHERE id=?", (body.snapshot_id,)).fetchone()
        assert_snapshot_status(snap, "frozen")
        if snap["council_id"] != prop["council_id"]:
            raise HTTPException(409, "快照与议事会不匹配")
        now = time.time()
        conn.execute(
            "UPDATE proposals SET status='voting', snapshot_id=?, published_at=?, voting_ends_at=? WHERE id=?",
            (body.snapshot_id, now, now + body.voting_secs, proposal_id),
        )
        audit(conn, user["username"], "proposal.publish", prop["code"], f"snap={body.snapshot_id}")
        conn.commit()
        return get_proposal(proposal_id, user)


@router.post("/{proposal_id}/tally")
def tally_proposal(proposal_id: int, user=Depends(require_roles("admin", "delegate"))):
    with connect() as conn:
        prop = conn.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
        assert_proposal_status(prop, "voting")
        if prop["voting_ends_at"] and time.time() < prop["voting_ends_at"]:
            raise HTTPException(409, "投票未结束")
        council = conn.execute("SELECT * FROM councils WHERE id=?", (prop["council_id"],)).fetchone()
        snap = conn.execute(
            "SELECT * FROM power_snapshots WHERE id=?", (prop["snapshot_id"],)
        ).fetchone()
        reached, passed = quorum_ok(
            prop["yes_power"],
            prop["no_power"],
            prop["abstain_power"],
            snap["total_power"],
            council["quorum_bps"],
            council["pass_bps"],
        )
        status = "passed" if passed else "failed"
        if not reached:
            status = "failed"
        conn.execute("UPDATE proposals SET status=? WHERE id=?", (status, proposal_id))
        audit(conn, user["username"], "proposal.tally", prop["code"], status)
        conn.commit()
        return get_proposal(proposal_id, user)


@router.post("/{proposal_id}/cancel")
def cancel_proposal(proposal_id: int, user=Depends(require_roles("admin", "guardian"))):
    with connect() as conn:
        prop = conn.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
        assert_proposal_status(prop, "draft", "published", "voting")
        conn.execute("UPDATE proposals SET status='cancelled' WHERE id=?", (proposal_id,))
        audit(conn, user["username"], "proposal.cancel", prop["code"], "取消")
        conn.commit()
        return get_proposal(proposal_id, user)
