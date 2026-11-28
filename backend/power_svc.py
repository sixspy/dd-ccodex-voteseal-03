"""委托算力。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import current_user, require_roles
from db import audit, connect, row_to_dict, rows_to_list

router = APIRouter(prefix="/api/power", tags=["power"])


class DelegateIn(BaseModel):
    address: str
    display_name: str
    voting_power: float = Field(gt=0)
    note: str = ""


class DelegationIn(BaseModel):
    code: str
    from_address: str
    to_address: str
    amount: float = Field(gt=0)
    note: str = ""


@router.get("/delegates")
def list_delegates(user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(conn.execute("SELECT * FROM delegates ORDER BY voting_power DESC").fetchall())


@router.post("/delegates")
def upsert_delegate(body: DelegateIn, user=Depends(require_roles("admin"))):
    with connect() as conn:
        existing = conn.execute(
            "SELECT * FROM delegates WHERE address=?", (body.address,)
        ).fetchone()
        now = time.time()
        if existing:
            conn.execute(
                "UPDATE delegates SET display_name=?, voting_power=?, status='active', note=? WHERE id=?",
                (body.display_name, body.voting_power, body.note, existing["id"]),
            )
            audit(conn, user["username"], "delegate.update", body.address, str(body.voting_power))
        else:
            conn.execute(
                "INSERT INTO delegates(address,display_name,voting_power,status,joined_at,note) "
                "VALUES(?,?,?,?,?,?)",
                (body.address, body.display_name, body.voting_power, "active", now, body.note),
            )
            audit(conn, user["username"], "delegate.create", body.address, str(body.voting_power))
        conn.commit()
        return row_to_dict(
            conn.execute("SELECT * FROM delegates WHERE address=?", (body.address,)).fetchone()
        )


@router.get("/delegations")
def list_delegations(user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(conn.execute("SELECT * FROM delegations ORDER BY id DESC").fetchall())


@router.post("/delegations")
def create_delegation(body: DelegationIn, user=Depends(require_roles("admin", "delegate"))):
    with connect() as conn:
        src = conn.execute("SELECT * FROM delegates WHERE address=?", (body.from_address,)).fetchone()
        if not src or src["status"] != "active":
            raise HTTPException(404, "委托方不存在或已停用")
        if body.amount > src["voting_power"]:
            raise HTTPException(409, "委托数量超过可用算力")
        if conn.execute("SELECT 1 FROM delegations WHERE code=?", (body.code,)).fetchone():
            raise HTTPException(409, "委托单号已存在")
        dst = conn.execute("SELECT * FROM delegates WHERE address=?", (body.to_address,)).fetchone()
        if not dst:
            raise HTTPException(404, "接收方地址未登记")
        conn.execute(
            "UPDATE delegates SET voting_power=voting_power-? WHERE id=?",
            (body.amount, src["id"]),
        )
        conn.execute(
            "UPDATE delegates SET voting_power=voting_power+? WHERE id=?",
            (body.amount, dst["id"]),
        )
        conn.execute(
            "INSERT INTO delegations(code,from_address,to_address,amount,status,created_at,note) "
            "VALUES(?,?,?,?,?,?,?)",
            (body.code, body.from_address, body.to_address, body.amount, "active", time.time(), body.note),
        )
        audit(conn, user["username"], "delegation.create", body.code, f"{body.amount}")
        conn.commit()
        return row_to_dict(
            conn.execute("SELECT * FROM delegations WHERE code=?", (body.code,)).fetchone()
        )


@router.post("/delegations/{code}/revoke")
def revoke_delegation(code: str, user=Depends(require_roles("admin", "delegate"))):
    with connect() as conn:
        row = conn.execute("SELECT * FROM delegations WHERE code=?", (code,)).fetchone()
        if not row:
            raise HTTPException(404, "委托单不存在")
        if row["status"] != "active":
            raise HTTPException(409, "委托单不可撤销")
        src = conn.execute("SELECT * FROM delegates WHERE address=?", (row["from_address"],)).fetchone()
        dst = conn.execute("SELECT * FROM delegates WHERE address=?", (row["to_address"],)).fetchone()
        if not src or not dst:
            raise HTTPException(409, "委托地址缺失")
        if dst["voting_power"] < row["amount"]:
            raise HTTPException(409, "接收方算力不足以回退")
        conn.execute(
            "UPDATE delegates SET voting_power=voting_power-? WHERE id=?",
            (row["amount"], dst["id"]),
        )
        conn.execute(
            "UPDATE delegates SET voting_power=voting_power+? WHERE id=?",
            (row["amount"], src["id"]),
        )
        conn.execute("UPDATE delegations SET status='revoked' WHERE id=?", (row["id"],))
        audit(conn, user["username"], "delegation.revoke", code, "撤销委托")
        conn.commit()
        return row_to_dict(conn.execute("SELECT * FROM delegations WHERE code=?", (code,)).fetchone())
