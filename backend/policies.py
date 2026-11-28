"""议决策略与状态闸。"""
from __future__ import annotations

from fastapi import HTTPException

from models import PROPOSAL_STATES, SNAPSHOT_STATES, TIMELOCK_STATES


def assert_proposal_status(row, *allowed: str) -> None:
    if row is None:
        raise HTTPException(404, "提案不存在")
    if row["status"] not in allowed:
        raise HTTPException(409, f"提案状态不允许：当前={row['status']} 允许={allowed}")


def assert_snapshot_status(row, *allowed: str) -> None:
    if row is None:
        raise HTTPException(404, "快照不存在")
    if row["status"] not in allowed:
        raise HTTPException(409, f"快照状态不允许：当前={row['status']} 允许={allowed}")


def assert_queue_status(row, *allowed: str) -> None:
    if row is None:
        raise HTTPException(404, "时锁条目不存在")
    if row["status"] not in allowed:
        raise HTTPException(409, f"时锁状态不允许：当前={row['status']} 允许={allowed}")


def assert_council_active(row) -> None:
    if row is None:
        raise HTTPException(404, "议事会不存在")
    if row["status"] != "active":
        raise HTTPException(409, "议事会未激活")


def quorum_ok(yes: float, no: float, abstain: float, total: float, quorum_bps: int, pass_bps: int) -> tuple[bool, bool]:
    cast = yes + no + abstain
    if total <= 0:
        return False, False
    reached = (cast / total) * 10000 >= quorum_bps
    passed = reached and (yes / max(cast, 1e-9)) * 10000 >= pass_bps
    return reached, passed


def known_states() -> dict:
    return {
        "proposal": list(PROPOSAL_STATES),
        "snapshot": list(SNAPSHOT_STATES),
        "timelock": list(TIMELOCK_STATES),
    }
