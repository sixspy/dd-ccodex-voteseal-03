"""历史检索。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from auth import current_user
from db import connect, rows_to_list

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("/timeline")
def timeline(limit: int = 50, user=Depends(current_user)):
    limit = max(1, min(limit, 200))
    with connect() as conn:
        audits = rows_to_list(
            conn.execute(
                "SELECT code, actor, action, target, detail, created_at, 'audit' AS kind "
                "FROM audit_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        )
        receipts = rows_to_list(
            conn.execute(
                "SELECT code, executed_by AS actor, 'execute' AS action, "
                "printf('proposal:%s', proposal_id) AS target, tx_digest AS detail, created_at, "
                "'receipt' AS kind FROM execution_receipts ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        )
        vetoes = rows_to_list(
            conn.execute(
                "SELECT code, guardian AS actor, 'veto' AS action, "
                "printf('proposal:%s', proposal_id) AS target, reason AS detail, created_at, "
                "'veto' AS kind FROM veto_records ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        )
        merged = audits + receipts + vetoes
        merged.sort(key=lambda x: x.get("created_at") or 0, reverse=True)
        return merged[:limit]
