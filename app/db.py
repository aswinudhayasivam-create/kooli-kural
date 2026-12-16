"""SQLite store: the rate tables and the issued slips.

The rate tables are loaded from the notification data at start-up and rewritten
on every start, so a redeploy can never serve a rate table that has drifted
from the source file. Slips are kept as issued.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from . import rates_data

DEFAULT_PATH = "data/koolikural.db"


def db_path() -> str:
    return os.environ.get("DB_PATH", DEFAULT_PATH)


def connect() -> sqlite3.Connection:
    path = db_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS employment (
    code            TEXT PRIMARY KEY,
    name_en         TEXT NOT NULL,
    name_ta         TEXT NOT NULL,
    short_en        TEXT,
    short_ta        TEXT,
    order_no        TEXT,
    order_dept      TEXT,
    order_date      TEXT,
    gazette         TEXT,
    effective_from  TEXT,
    source_url      TEXT,
    da_statement    TEXT,
    da_authority    TEXT,
    da_date         TEXT,
    da_effective    TEXT,
    da_per_point    TEXT,
    da_points       INTEGER,
    da_monthly      TEXT,
    da_base_points  INTEGER,
    da_cpi          TEXT,
    da_source_url   TEXT
);

CREATE TABLE IF NOT EXISTS zone (
    employment  TEXT NOT NULL,
    code        TEXT NOT NULL,
    label       TEXT NOT NULL,
    definition  TEXT NOT NULL,
    PRIMARY KEY (employment, code)
);

CREATE TABLE IF NOT EXISTS job_class (
    employment  TEXT NOT NULL,
    name_en     TEXT NOT NULL,
    name_ta     TEXT,
    basic_json  TEXT NOT NULL,
    sort        INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (employment, name_en)
);

CREATE TABLE IF NOT EXISTS slip (
    id              TEXT PRIMARY KEY,
    token           TEXT NOT NULL,
    issued_at       TEXT NOT NULL,
    employment      TEXT NOT NULL,
    job_class       TEXT NOT NULL,
    zone            TEXT NOT NULL,
    hours           TEXT NOT NULL,
    days            TEXT NOT NULL,
    paid_amount     TEXT NOT NULL,
    paid_period     TEXT NOT NULL,
    monthly_minimum TEXT NOT NULL,
    weekly_minimum  TEXT NOT NULL,
    paid_weekly     TEXT NOT NULL,
    shortfall       TEXT NOT NULL,
    employer        TEXT,
    employer_key    TEXT,
    transcript      TEXT,
    payload         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def init() -> None:
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        conn.execute(
            "INSERT OR IGNORE INTO meta (key, value) VALUES ('salt', ?)",
            (secrets.token_hex(16),),
        )
        _load_rates(conn)
        conn.commit()
    finally:
        conn.close()


def _load_rates(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM employment")
    conn.execute("DELETE FROM zone")
    conn.execute("DELETE FROM job_class")
    for emp in rates_data.EMPLOYMENTS:
        order = emp["order"]
        da = emp["da"]
        conn.execute(
            """INSERT INTO employment (code, name_en, name_ta, short_en, short_ta,
                   order_no, order_dept, order_date, gazette, effective_from,
                   source_url, da_statement, da_authority, da_date, da_effective,
                   da_per_point, da_points, da_monthly, da_base_points, da_cpi,
                   da_source_url)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                emp["code"], emp["name_en"], emp["name_ta"], emp["short_en"],
                emp["short_ta"], order["number"], order["department"],
                order["date"], order["gazette"], order["effective_from"],
                order["source_url"], da["statement"], da["authority"], da["date"],
                da["effective_from"], da["per_point"], da["points"],
                da["monthly"], da["base_points"], da["cpi"], da["source_url"],
            ),
        )
        for code, label, definition in emp["zones"]:
            conn.execute(
                "INSERT INTO zone (employment, code, label, definition) VALUES (?,?,?,?)",
                (emp["code"], code, label, definition),
            )
        for sort, (name_en, name_ta, _band) in enumerate(emp["classes"]):
            rates = {
                z[0]: str(rates_data.rate_for(emp, name_en, z[0]))
                for z in emp["zones"]
            }
            conn.execute(
                """INSERT INTO job_class (employment, name_en, name_ta, basic_json, sort)
                   VALUES (?,?,?,?,?)""",
                (emp["code"], name_en, name_ta, json.dumps(rates), sort),
            )


# --------------------------------------------------------------------------
# Reads
# --------------------------------------------------------------------------

def employments() -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM employment ORDER BY rowid").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def employment(code: str) -> dict | None:
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM employment WHERE code = ?", (code,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def zones(code: str) -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT * FROM zone WHERE employment = ? ORDER BY code", (code,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def classes(code: str) -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT * FROM job_class WHERE employment = ? ORDER BY sort", (code,)
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["basic"] = json.loads(d.pop("basic_json"))
            out.append(d)
        return out
    finally:
        conn.close()


def class_rates(code: str, name_en: str) -> dict | None:
    conn = connect()
    try:
        row = conn.execute(
            "SELECT * FROM job_class WHERE employment = ? AND name_en = ?",
            (code, name_en),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["basic"] = json.loads(d.pop("basic_json"))
        return d
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Slips
# --------------------------------------------------------------------------

def _employer_key(conn: sqlite3.Connection, employer: str) -> str | None:
    if not employer or not employer.strip():
        return None
    salt = conn.execute("SELECT value FROM meta WHERE key = 'salt'").fetchone()[0]
    normalised = " ".join(employer.lower().split())
    digest = hashlib.sha256((salt + normalised).encode("utf-8")).hexdigest()
    return digest[:8].upper()


def save_slip(payload: dict, employer: str = "", transcript: str = "") -> tuple[str, str]:
    """Store a slip. Returns (id, token); the token is what the URL needs."""
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    slip_id = "KK-" + "".join(secrets.choice(alphabet) for _ in range(8))
    token = secrets.token_urlsafe(24)
    conn = connect()
    try:
        key = _employer_key(conn, employer)
        conn.execute(
            """INSERT INTO slip (id, token, issued_at, employment, job_class, zone,
                   hours, days, paid_amount, paid_period, monthly_minimum,
                   weekly_minimum, paid_weekly, shortfall, employer, employer_key,
                   transcript, payload)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                slip_id, token,
                datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
                payload["employment"], payload["job_class"], payload["zone"],
                payload["hours_week"], payload["days_worked"],
                payload["paid_amount"], payload["paid_period"],
                payload["monthly_minimum"], payload["weekly_minimum"],
                payload["paid_weekly"], payload["shortfall"],
                employer.strip() or None, key, transcript or None,
                json.dumps(payload),
            ),
        )
        conn.commit()
        return slip_id, token
    finally:
        conn.close()


def get_slip(slip_id: str, token: str) -> dict | None:
    conn = connect()
    try:
        row = conn.execute(
            "SELECT * FROM slip WHERE id = ? AND token = ?", (slip_id, token)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["payload"] = json.loads(d["payload"])
        return d
    finally:
        conn.close()


def pattern() -> dict:
    """Anonymous counts by employer. Never a name, never a worker."""
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT employer_key,
                      COUNT(*) AS slips,
                      SUM(CASE WHEN CAST(shortfall AS REAL) > 0 THEN 1 ELSE 0 END) AS with_shortfall,
                      SUM(CAST(shortfall AS REAL)) AS total_shortfall,
                      MIN(issued_at) AS first_seen,
                      MAX(issued_at) AS last_seen
               FROM slip
               WHERE employer_key IS NOT NULL
               GROUP BY employer_key
               HAVING COUNT(*) >= 1
               ORDER BY slips DESC, total_shortfall DESC"""
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM slip").fetchone()[0]
        with_short = conn.execute(
            "SELECT COUNT(*) FROM slip WHERE CAST(shortfall AS REAL) > 0"
        ).fetchone()[0]
        return {
            "employers": [dict(r) for r in rows],
            "total_slips": total,
            "slips_with_shortfall": with_short,
        }
    finally:
        conn.close()


def dec(value) -> Decimal:
    return Decimal(str(value))
