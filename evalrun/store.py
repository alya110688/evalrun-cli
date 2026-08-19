"""Sqlite persistence for evaluation runs and per-case results."""

import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cases_path TEXT NOT NULL,
    scorer TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    passed INTEGER NOT NULL DEFAULT 0,
    total INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    case_id TEXT NOT NULL,
    passed INTEGER NOT NULL,
    expected TEXT NOT NULL,
    actual TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS results_run_idx ON results(run_id);
"""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path):
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def start_run(conn, cases_path, scorer):
    cur = conn.execute(
        "INSERT INTO runs (cases_path, scorer, started_at) VALUES (?, ?, ?)",
        (str(cases_path), scorer, _now()),
    )
    conn.commit()
    return int(cur.lastrowid)


def record_result(conn, run_id, case_id, passed, expected, actual):
    conn.execute(
        "INSERT INTO results (run_id, case_id, passed, expected, actual)"
        " VALUES (?, ?, ?, ?, ?)",
        (run_id, case_id, 1 if passed else 0, expected, actual),
    )
    conn.commit()


def finish_run(conn, run_id, passed, total):
    conn.execute(
        "UPDATE runs SET finished_at = ?, passed = ?, total = ? WHERE id = ?",
        (_now(), passed, total, run_id),
    )
    conn.commit()


def results_for_run(conn, run_id):
    rows = conn.execute(
        "SELECT case_id, passed, expected, actual FROM results"
        " WHERE run_id = ? ORDER BY id",
        (run_id,),
    )
    return [dict(row) for row in rows]


def recent_runs(conn, limit=5):
    rows = conn.execute(
        "SELECT id, cases_path, scorer, started_at, passed, total"
        " FROM runs ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    return [dict(row) for row in rows]
