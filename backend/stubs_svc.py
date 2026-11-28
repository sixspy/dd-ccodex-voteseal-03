"""外部空桩：一层 RPC 与 Snapshot 预言机。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/stubs", tags=["stubs"])


@router.get("")
def list_stubs():
    return [
        {
            "name": "l1_rpc",
            "title": "一层 RPC 桥",
            "status": "stub",
            "note": "未接通主网节点，调用一律 501",
        },
        {
            "name": "snapshot_oracle",
            "title": "链下 Snapshot 预言机",
            "status": "stub",
            "note": "链下空间投票源未实现，调用一律 501",
        },
    ]


@router.post("/l1_rpc/call")
def l1_rpc_call():
    raise HTTPException(501, "l1_rpc 空桩未实现")


@router.post("/snapshot_oracle/pull")
def snapshot_oracle_pull():
    raise HTTPException(501, "snapshot_oracle 空桩未实现")
