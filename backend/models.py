"""领域常量与用户表。"""
from __future__ import annotations

PRODUCT_NAME = "议决时锁台"
SKELETON = (
    "DAO 议决台按议事会与委托算力冻结投票权快照，"
    "提案过法定人数后进入时锁队列，到期方可写入执行回执，"
    "监护否决与争用锁贯穿升正路径。"
)
DOMAIN = "其它垂类行业"
SUB_DIRECTION = "web3 区块链 链上治理"

USERS = {
    "admin": {"password": "admin123", "role": "admin", "display": "管理员"},
    "delegate": {"password": "delegate123", "role": "delegate", "display": "委托人"},
    "guardian": {"password": "guardian123", "role": "guardian", "display": "监护人"},
    "viewer": {"password": "viewer123", "role": "viewer", "display": "只读"},
}

PROPOSAL_STATES = (
    "draft",
    "published",
    "voting",
    "passed",
    "failed",
    "queued",
    "executed",
    "vetoed",
    "cancelled",
)

TIMELOCK_STATES = ("queued", "ready", "executed", "cancelled", "vetoed")
SNAPSHOT_STATES = ("draft", "frozen", "void")
