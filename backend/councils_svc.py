"""议事会。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import current_user, require_roles
from db import audit, connect, row_to_dict, rows_to_list
from policies import assert_council_active

router = APIRouter(prefix="/api/councils", tags=["councils"])


class CouncilIn(BaseModel):
    code: str
    title: str
    chain_id: int = 1
    quorum_bps: int = Field(ge=1, le=10000, default=4000)
    pass_bps: int = Field(ge=1, le=10000, default=5000)
    timelock_secs: int = Field(ge=60, default=86400)
    note: str = ""


@router.get("")
def list_councils(user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(conn.execute("SELECT * FROM councils ORDER BY id").fetchall())


@router.get("/{council_id}")
def get_council(council_id: int, user=Depends(current_user)):
    with connect() as conn:
        row = conn.execute("SELECT * FROM councils WHERE id=?", (council_id,)).fetchone()
        if not row:
            raise HTTPException(404, "议事会不存在")
        return row_to_dict(row)


@router.post("")
def create_council(body: CouncilIn, user=Depends(require_roles("admin"))):
    with connect() as conn:
        if conn.execute("SELECT 1 FROM councils WHERE code=?", (body.code,)).fetchone():
            raise HTTPException(409, "议事会代码已存在")
        cur = conn.execute(
            "INSERT INTO councils(code,title,chain_id,quorum_bps,pass_bps,timelock_secs,status,note) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                body.code,
                body.title,
                body.chain_id,
                body.quorum_bps,
                body.pass_bps,
                body.timelock_secs,
                "active",
                body.note,
            ),
        )
        audit(conn, user["username"], "council.create", body.code, body.title)
        conn.commit()
        return get_council(cur.lastrowid, user)


@router.post("/{council_id}/freeze")
def freeze_council(council_id: int, user=Depends(require_roles("admin", "guardian"))):
    with connect() as conn:
        row = conn.execute("SELECT * FROM councils WHERE id=?", (council_id,)).fetchone()
        assert_council_active(row)
        conn.execute("UPDATE councils SET status='frozen' WHERE id=?", (council_id,))
        audit(conn, user["username"], "council.freeze", row["code"], "冻结议事会")
        conn.commit()
        return row_to_dict(conn.execute("SELECT * FROM councils WHERE id=?", (council_id,)).fetchone())


@router.post("/{council_id}/activate")
def activate_council(council_id: int, user=Depends(require_roles("admin"))):
    with connect() as conn:
        row = conn.execute("SELECT * FROM councils WHERE id=?", (council_id,)).fetchone()
        if not row:
            raise HTTPException(404, "议事会不存在")
        conn.execute("UPDATE councils SET status='active' WHERE id=?", (council_id,))
        audit(conn, user["username"], "council.activate", row["code"], "重新激活")
        conn.commit()
        return row_to_dict(conn.execute("SELECT * FROM councils WHERE id=?", (council_id,)).fetchone())
