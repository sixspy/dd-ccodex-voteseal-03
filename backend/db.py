"""SQLite 初始化与种子。"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path

from models import DOMAIN, PRODUCT_NAME, SKELETON, SUB_DIRECTION, USERS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DB_PATH = DATA / "app.db"
FIXTURES = ROOT / "fixtures"
FRONTEND = ROOT / "frontend"

PRODUCT_META = {
    "name": PRODUCT_NAME,
    "skeleton": SKELETON,
    "domain": DOMAIN,
    "sub": SUB_DIRECTION,
}


def connect() -> sqlite3.Connection:
    DATA.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS councils(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  title TEXT NOT NULL,
  chain_id INTEGER NOT NULL,
  quorum_bps INTEGER NOT NULL,
  pass_bps INTEGER NOT NULL,
  timelock_secs INTEGER NOT NULL,
  status TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS delegates(
  id INTEGER PRIMARY KEY,
  address TEXT UNIQUE NOT NULL,
  display_name TEXT NOT NULL,
  voting_power REAL NOT NULL,
  status TEXT NOT NULL,
  joined_at REAL NOT NULL,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS delegations(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  from_address TEXT NOT NULL,
  to_address TEXT NOT NULL,
  amount REAL NOT NULL,
  status TEXT NOT NULL,
  created_at REAL NOT NULL,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS power_snapshots(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  council_id INTEGER NOT NULL REFERENCES councils(id),
  block_label TEXT NOT NULL,
  status TEXT NOT NULL,
  total_power REAL NOT NULL DEFAULT 0,
  created_at REAL NOT NULL,
  frozen_at REAL,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS snapshot_rows(
  id INTEGER PRIMARY KEY,
  snapshot_id INTEGER NOT NULL REFERENCES power_snapshots(id),
  address TEXT NOT NULL,
  power REAL NOT NULL,
  UNIQUE(snapshot_id, address)
);
CREATE TABLE IF NOT EXISTS proposals(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  council_id INTEGER NOT NULL REFERENCES councils(id),
  snapshot_id INTEGER REFERENCES power_snapshots(id),
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  calldata_digest TEXT NOT NULL,
  status TEXT NOT NULL,
  author TEXT NOT NULL,
  yes_power REAL NOT NULL DEFAULT 0,
  no_power REAL NOT NULL DEFAULT 0,
  abstain_power REAL NOT NULL DEFAULT 0,
  published_at REAL,
  voting_ends_at REAL,
  created_at REAL NOT NULL,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS ballots(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  proposal_id INTEGER NOT NULL REFERENCES proposals(id),
  voter TEXT NOT NULL,
  choice TEXT NOT NULL,
  power REAL NOT NULL,
  created_at REAL NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  UNIQUE(proposal_id, voter)
);
CREATE TABLE IF NOT EXISTS timelock_queue(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  proposal_id INTEGER NOT NULL REFERENCES proposals(id),
  council_id INTEGER NOT NULL REFERENCES councils(id),
  status TEXT NOT NULL,
  eta_at REAL NOT NULL,
  queued_at REAL NOT NULL,
  executed_at REAL,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS execution_receipts(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  proposal_id INTEGER NOT NULL REFERENCES proposals(id),
  queue_id INTEGER REFERENCES timelock_queue(id),
  status TEXT NOT NULL,
  tx_digest TEXT NOT NULL,
  executed_by TEXT NOT NULL,
  created_at REAL NOT NULL,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS veto_records(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  proposal_id INTEGER NOT NULL REFERENCES proposals(id),
  queue_id INTEGER REFERENCES timelock_queue(id),
  guardian TEXT NOT NULL,
  reason TEXT NOT NULL,
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS resource_locks(
  id INTEGER PRIMARY KEY,
  resource_key TEXT UNIQUE NOT NULL,
  holder TEXT NOT NULL,
  reason TEXT NOT NULL,
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_logs(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  target TEXT NOT NULL,
  detail TEXT NOT NULL,
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY,
  username TEXT NOT NULL,
  role TEXT NOT NULL,
  created_at REAL NOT NULL
);
"""


def _load_json(name: str):
    path = FIXTURES / name
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def seed(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) c FROM councils").fetchone()["c"] > 0:
        return
    now = time.time()
    # fixtures 内为相对偏移锚点；统一换算到冷启动时刻，避免墙钟漂移导致投票窗过期
    anchor = 1732700000.0

    def _t(v):
        if v is None:
            return None
        return now + (float(v) - anchor)

    for row in _load_json("councils.json"):
        conn.execute(
            "INSERT INTO councils(code,title,chain_id,quorum_bps,pass_bps,timelock_secs,status,note) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                row["code"],
                row["title"],
                row["chain_id"],
                row["quorum_bps"],
                row["pass_bps"],
                row["timelock_secs"],
                row["status"],
                row.get("note", ""),
            ),
        )
    for row in _load_json("delegates.json"):
        conn.execute(
            "INSERT INTO delegates(address,display_name,voting_power,status,joined_at,note) "
            "VALUES(?,?,?,?,?,?)",
            (
                row["address"],
                row["display_name"],
                row["voting_power"],
                row["status"],
                _t(row.get("joined_at", anchor)),
                row.get("note", ""),
            ),
        )
    for row in _load_json("delegations.json"):
        conn.execute(
            "INSERT INTO delegations(code,from_address,to_address,amount,status,created_at,note) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                row["code"],
                row["from_address"],
                row["to_address"],
                row["amount"],
                row["status"],
                _t(row.get("created_at", anchor)),
                row.get("note", ""),
            ),
        )
    for row in _load_json("power_snapshots.json"):
        conn.execute(
            "INSERT INTO power_snapshots(code,council_id,block_label,status,total_power,created_at,frozen_at,note) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                row["code"],
                row["council_id"],
                row["block_label"],
                row["status"],
                row.get("total_power", 0),
                _t(row.get("created_at", anchor)),
                _t(row.get("frozen_at")),
                row.get("note", ""),
            ),
        )
    for row in _load_json("snapshot_rows.json"):
        conn.execute(
            "INSERT INTO snapshot_rows(snapshot_id,address,power) VALUES(?,?,?)",
            (row["snapshot_id"], row["address"], row["power"]),
        )
    for row in _load_json("proposals.json"):
        conn.execute(
            "INSERT INTO proposals(code,council_id,snapshot_id,title,body,calldata_digest,status,author,"
            "yes_power,no_power,abstain_power,published_at,voting_ends_at,created_at,note) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                row["code"],
                row["council_id"],
                row.get("snapshot_id"),
                row["title"],
                row["body"],
                row["calldata_digest"],
                row["status"],
                row["author"],
                row.get("yes_power", 0),
                row.get("no_power", 0),
                row.get("abstain_power", 0),
                _t(row.get("published_at")),
                _t(row.get("voting_ends_at")),
                _t(row.get("created_at", anchor)),
                row.get("note", ""),
            ),
        )
    for row in _load_json("ballots.json"):
        conn.execute(
            "INSERT INTO ballots(code,proposal_id,voter,choice,power,created_at,note) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                row["code"],
                row["proposal_id"],
                row["voter"],
                row["choice"],
                row["power"],
                _t(row.get("created_at", anchor)),
                row.get("note", ""),
            ),
        )
    for row in _load_json("timelock_queue.json"):
        conn.execute(
            "INSERT INTO timelock_queue(code,proposal_id,council_id,status,eta_at,queued_at,executed_at,note) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                row["code"],
                row["proposal_id"],
                row["council_id"],
                row["status"],
                _t(row["eta_at"]),
                _t(row.get("queued_at", anchor)),
                _t(row.get("executed_at")),
                row.get("note", ""),
            ),
        )
    for row in _load_json("execution_receipts.json"):
        conn.execute(
            "INSERT INTO execution_receipts(code,proposal_id,queue_id,status,tx_digest,executed_by,created_at,note) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                row["code"],
                row["proposal_id"],
                row.get("queue_id"),
                row["status"],
                row["tx_digest"],
                row["executed_by"],
                _t(row.get("created_at", anchor)),
                row.get("note", ""),
            ),
        )
    for row in _load_json("veto_records.json"):
        conn.execute(
            "INSERT INTO veto_records(code,proposal_id,queue_id,guardian,reason,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (
                row["code"],
                row["proposal_id"],
                row.get("queue_id"),
                row["guardian"],
                row["reason"],
                _t(row.get("created_at", anchor)),
            ),
        )
    for row in _load_json("audit_logs.json"):
        conn.execute(
            "INSERT INTO audit_logs(code,actor,action,target,detail,created_at) VALUES(?,?,?,?,?,?)",
            (
                row["code"],
                row["actor"],
                row["action"],
                row["target"],
                row["detail"],
                _t(row.get("created_at", anchor)),
            ),
        )
    conn.commit()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        seed(conn)


def row_to_dict(row: sqlite3.Row | None):
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


def rows_to_list(rows) -> list:
    return [row_to_dict(r) for r in rows]


def audit(conn: sqlite3.Connection, actor: str, action: str, target: str, detail: str) -> None:
    # 毫秒+随机，避免同毫秒连写撞 UNIQUE(code)
    code = f"AUD-{int(time.time() * 1000) % 10_000_000:07d}-{os.urandom(3).hex()}"
    conn.execute(
        "INSERT INTO audit_logs(code,actor,action,target,detail,created_at) VALUES(?,?,?,?,?,?)",
        (code, actor, action, target, detail, time.time()),
    )


def require_users():
    return USERS
