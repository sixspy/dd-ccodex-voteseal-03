"""投票。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import current_user, require_roles
from db import audit, connect, row_to_dict, rows_to_list
from locks import release, try_acquire
from policies import assert_proposal_status

router = APIRouter(prefix="/api/ballots", tags=["ballots"])


class BallotIn(BaseModel):
    code: str
    proposal_id: int
    voter: str
    choice: str = Field(pattern="^(yes|no|abstain)$")
    note: str = ""


@router.get("")
def list_ballots(proposal_id: int | None = None, user=Depends(current_user)):
    with connect() as conn:
        if proposal_id:
            rows = conn.execute(
                "SELECT * FROM ballots WHERE proposal_id=? ORDER BY id", (proposal_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM ballots ORDER BY id DESC LIMIT 200").fetchall()
        return rows_to_list(rows)


@router.post("")
def cast_ballot(body: BallotIn, user=Depends(require_roles("admin", "delegate"))):
    key = f"proposal-vote:{body.proposal_id}"
    with connect() as conn:
        if not try_acquire(conn, key, user["username"], "cast-ballot"):
            raise HTTPException(409, "同提案投票争用中")
        try:
            prop = conn.execute("SELECT * FROM proposals WHERE id=?", (body.proposal_id,)).fetchone()
            assert_proposal_status(prop, "voting")
            if prop["voting_ends_at"] and time.time() > prop["voting_ends_at"]:
                raise HTTPException(409, "投票已截止")
            if conn.execute(
                "SELECT 1 FROM ballots WHERE proposal_id=? AND voter=?",
                (body.proposal_id, body.voter),
            ).fetchone():
                raise HTTPException(409, "该地址已投票")
            row = conn.execute(
                "SELECT * FROM snapshot_rows WHERE snapshot_id=? AND address=?",
                (prop["snapshot_id"], body.voter),
            ).fetchone()
            if not row or row["power"] <= 0:
                raise HTTPException(409, "快照中无投票权")
            power = float(row["power"])
            conn.execute(
                "INSERT INTO ballots(code,proposal_id,voter,choice,power,created_at,note) "
                "VALUES(?,?,?,?,?,?,?)",
                (body.code, body.proposal_id, body.voter, body.choice, power, time.time(), body.note),
            )
            col = {"yes": "yes_power", "no": "no_power", "abstain": "abstain_power"}[body.choice]
            conn.execute(f"UPDATE proposals SET {col}={col}+? WHERE id=?", (power, body.proposal_id))
            audit(conn, user["username"], "ballot.cast", body.code, f"{body.choice}:{power}")
            conn.commit()
        finally:
            release(conn, key, user["username"])
            conn.commit()
        return row_to_dict(conn.execute("SELECT * FROM ballots WHERE code=?", (body.code,)).fetchone())
