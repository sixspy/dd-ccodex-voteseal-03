"""投票权快照。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import current_user, require_roles
from db import audit, connect, row_to_dict, rows_to_list
from locks import release, try_acquire
from policies import assert_council_active, assert_snapshot_status

router = APIRouter(prefix="/api/snapshots", tags=["snapshots"])


class SnapshotIn(BaseModel):
    code: str
    council_id: int
    block_label: str
    note: str = ""


@router.get("")
def list_snapshots(user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(conn.execute("SELECT * FROM power_snapshots ORDER BY id DESC").fetchall())


@router.get("/{snapshot_id}")
def get_snapshot(snapshot_id: int, user=Depends(current_user)):
    with connect() as conn:
        snap = conn.execute("SELECT * FROM power_snapshots WHERE id=?", (snapshot_id,)).fetchone()
        if not snap:
            raise HTTPException(404, "快照不存在")
        rows = rows_to_list(
            conn.execute(
                "SELECT * FROM snapshot_rows WHERE snapshot_id=? ORDER BY power DESC",
                (snapshot_id,),
            ).fetchall()
        )
        data = row_to_dict(snap)
        data["rows"] = rows
        return data


@router.post("")
def create_draft(body: SnapshotIn, user=Depends(require_roles("admin", "delegate"))):
    with connect() as conn:
        council = conn.execute("SELECT * FROM councils WHERE id=?", (body.council_id,)).fetchone()
        assert_council_active(council)
        if conn.execute("SELECT 1 FROM power_snapshots WHERE code=?", (body.code,)).fetchone():
            raise HTTPException(409, "快照编号已存在")
        cur = conn.execute(
            "INSERT INTO power_snapshots(code,council_id,block_label,status,total_power,created_at,note) "
            "VALUES(?,?,?,?,?,?,?)",
            (body.code, body.council_id, body.block_label, "draft", 0, time.time(), body.note),
        )
        sid = cur.lastrowid
        total = 0.0
        for d in conn.execute("SELECT * FROM delegates WHERE status='active'").fetchall():
            conn.execute(
                "INSERT INTO snapshot_rows(snapshot_id,address,power) VALUES(?,?,?)",
                (sid, d["address"], d["voting_power"]),
            )
            total += float(d["voting_power"])
        conn.execute("UPDATE power_snapshots SET total_power=? WHERE id=?", (total, sid))
        audit(conn, user["username"], "snapshot.draft", body.code, body.block_label)
        conn.commit()
        return get_snapshot(sid, user)


@router.post("/{snapshot_id}/freeze")
def freeze_snapshot(snapshot_id: int, user=Depends(require_roles("admin"))):
    key = f"snapshot:{snapshot_id}"
    with connect() as conn:
        if not try_acquire(conn, key, user["username"], "freeze-snapshot"):
            raise HTTPException(409, "快照争用中")
        try:
            snap = conn.execute("SELECT * FROM power_snapshots WHERE id=?", (snapshot_id,)).fetchone()
            assert_snapshot_status(snap, "draft")
            # 正式路径：同事务冻结
            conn.execute(
                "UPDATE power_snapshots SET status='frozen', frozen_at=? WHERE id=?",
                (time.time(), snapshot_id),
            )
            audit(conn, user["username"], "snapshot.freeze", snap["code"], "正式冻结")
            conn.commit()
        finally:
            release(conn, key, user["username"])
            conn.commit()
        return get_snapshot(snapshot_id, user)


@router.post("/{snapshot_id}/void")
def void_snapshot(snapshot_id: int, user=Depends(require_roles("admin", "guardian"))):
    with connect() as conn:
        snap = conn.execute("SELECT * FROM power_snapshots WHERE id=?", (snapshot_id,)).fetchone()
        assert_snapshot_status(snap, "draft", "frozen")
        used = conn.execute(
            "SELECT 1 FROM proposals WHERE snapshot_id=? AND status NOT IN ('draft','cancelled')",
            (snapshot_id,),
        ).fetchone()
        if used:
            raise HTTPException(409, "快照已被提案引用，禁止作废")
        conn.execute("UPDATE power_snapshots SET status='void' WHERE id=?", (snapshot_id,))
        audit(conn, user["username"], "snapshot.void", snap["code"], "作废快照")
        conn.commit()
        return get_snapshot(snapshot_id, user)
