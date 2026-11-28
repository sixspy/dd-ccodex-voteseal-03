"""审计查询。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from auth import current_user
from db import connect, rows_to_list

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
def list_audit(limit: int = 100, user=Depends(current_user)):
    limit = max(1, min(limit, 500))
    with connect() as conn:
        return rows_to_list(
            conn.execute(
                "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        )


@router.get("/enqueue-reconcile")
def enqueue_reconcile(user=Depends(current_user)):
    """跨表账实联查：提案 queued ⇔ 正式时锁行，缺一即账实不符。"""
    with connect() as conn:
        mismatches = []
        queued_props = conn.execute(
            "SELECT id, code FROM proposals WHERE status='queued' ORDER BY id"
        ).fetchall()
        for p in queued_props:
            row = conn.execute(
                "SELECT code FROM timelock_queue "
                "WHERE proposal_id=? AND status IN ('queued','ready')",
                (p["id"],),
            ).fetchone()
            if not row:
                mismatches.append(
                    {
                        "kind": "proposal_queued_without_queue_row",
                        "proposal_id": p["id"],
                        "proposal_code": p["code"],
                        "queue_code": None,
                        "detail": "提案已 queued 但时锁正式零行",
                    }
                )
        active_rows = conn.execute(
            "SELECT q.code AS queue_code, q.proposal_id AS pid, "
            "p.code AS proposal_code, p.status AS proposal_status "
            "FROM timelock_queue q JOIN proposals p ON p.id=q.proposal_id "
            "WHERE q.status IN ('queued','ready') ORDER BY q.id"
        ).fetchall()
        for r in active_rows:
            if r["proposal_status"] != "queued":
                mismatches.append(
                    {
                        "kind": "queue_row_proposal_not_queued",
                        "proposal_id": r["pid"],
                        "proposal_code": r["proposal_code"],
                        "queue_code": r["queue_code"],
                        "detail": f"时锁行在册但提案态={r['proposal_status']}",
                    }
                )
        return {
            "ok": not mismatches,
            "mismatches": mismatches,
            "queued_proposals": len(queued_props),
            "active_queue_rows": len(active_rows),
            "delta": len(queued_props) - len(active_rows),
        }
