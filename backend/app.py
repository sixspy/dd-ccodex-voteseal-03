"""议决时锁台 — FastAPI 入口。"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from audit_svc import router as audit_router
from auth import router as auth_router
from ballots_svc import router as ballots_router
from councils_svc import router as councils_router
from dashboard_svc import router as dashboard_router
from db import FRONTEND, PRODUCT_META, init_db
from execute_svc import router as execute_router
from history_svc import router as history_router
from locks import router as locks_router
from power_svc import router as power_router
from proposals_svc import router as proposals_router
from quorum_svc import router as quorum_router
from reports_svc import router as reports_router
from snapshots_svc import router as snapshots_router
from stubs_svc import router as stubs_router
from timelock_svc import router as timelock_router
from veto_svc import router as veto_router

PRODUCT = PRODUCT_META["name"]
SKELETON = PRODUCT_META["skeleton"]

app = FastAPI(title=PRODUCT, description=SKELETON)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (
    auth_router,
    dashboard_router,
    councils_router,
    power_router,
    snapshots_router,
    proposals_router,
    ballots_router,
    timelock_router,
    execute_router,
    veto_router,
    quorum_router,
    reports_router,
    history_router,
    locks_router,
    audit_router,
    stubs_router,
):
    app.include_router(r)


@app.on_event("startup")
def _startup() -> None:
    init_db()


@app.get("/api/health")
def health():
    from db import DB_PATH, connect

    with connect() as conn:
        councils = conn.execute("SELECT COUNT(*) c FROM councils").fetchone()["c"]
        proposals = conn.execute("SELECT COUNT(*) c FROM proposals").fetchone()["c"]
        queue = conn.execute("SELECT COUNT(*) c FROM timelock_queue").fetchone()["c"]
        tables = conn.execute(
            "SELECT COUNT(*) c FROM sqlite_master WHERE type='table'"
        ).fetchone()["c"]
    return {
        "ok": True,
        "product": PRODUCT,
        "domain": PRODUCT_META["domain"],
        "sub_direction": PRODUCT_META["sub"],
        "skeleton": SKELETON,
        "councils": councils,
        "proposals": proposals,
        "timelock": queue,
        "tables": tables,
        "db": str(DB_PATH),
    }


app.mount("/assets", StaticFiles(directory=str(FRONTEND)), name="assets")


@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")
