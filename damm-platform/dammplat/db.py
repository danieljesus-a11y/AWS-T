"""Persistencia SQLite (stdlib puro).

Guarda dispositivos, comandos, regras de parsing declarativas, amostras
coletadas e o historico de execucoes (auto-telemetria da plataforma).
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional

DEFAULT_DB_PATH = os.environ.get("DAMM_DB", "damm_platform.db")

_local = threading.local()


SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS devices (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL UNIQUE,
    host          TEXT    NOT NULL,
    port          INTEGER NOT NULL,
    site          TEXT,
    wake_sequence TEXT    NOT NULL DEFAULT '!',
    timeout_s     REAL    NOT NULL DEFAULT 5.0,
    enabled       INTEGER NOT NULL DEFAULT 1,
    created_at    REAL    NOT NULL
);

CREATE TABLE IF NOT EXISTS commands (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT    NOT NULL UNIQUE,
    payload        TEXT    NOT NULL,
    measurement    TEXT    NOT NULL,
    send_count     INTEGER NOT NULL DEFAULT 1,
    send_delay_ms  INTEGER NOT NULL DEFAULT 400,
    wake_delay_ms  INTEGER NOT NULL DEFAULT 1000,
    series_label   TEXT,
    series_values  TEXT    NOT NULL DEFAULT '[]',
    interval_s     INTEGER NOT NULL DEFAULT 60,
    enabled        INTEGER NOT NULL DEFAULT 1,
    created_at     REAL    NOT NULL
);

CREATE TABLE IF NOT EXISTS parse_rules (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    command_id   INTEGER NOT NULL REFERENCES commands(id) ON DELETE CASCADE,
    match_prefix TEXT    NOT NULL,
    field_name   TEXT    NOT NULL,
    value_type   TEXT    NOT NULL DEFAULT 'float',
    strip_suffix TEXT,
    sort_order   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS device_commands (
    device_id  INTEGER NOT NULL REFERENCES devices(id)  ON DELETE CASCADE,
    command_id INTEGER NOT NULL REFERENCES commands(id) ON DELETE CASCADE,
    PRIMARY KEY (device_id, command_id)
);

CREATE TABLE IF NOT EXISTS samples (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id    INTEGER NOT NULL REFERENCES devices(id)  ON DELETE CASCADE,
    command_id   INTEGER NOT NULL REFERENCES commands(id) ON DELETE CASCADE,
    series_value TEXT,
    ts_ns        INTEGER NOT NULL,
    fields_json  TEXT    NOT NULL,
    created_at   REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_samples_lookup
    ON samples (device_id, command_id, ts_ns DESC);

CREATE TABLE IF NOT EXISTS executions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id    INTEGER,
    command_id   INTEGER,
    started_at   REAL    NOT NULL,
    duration_ms  INTEGER NOT NULL,
    status       TEXT    NOT NULL,
    bytes_read   INTEGER NOT NULL DEFAULT 0,
    points       INTEGER NOT NULL DEFAULT 0,
    attempts     INTEGER NOT NULL DEFAULT 1,
    error        TEXT
);

CREATE INDEX IF NOT EXISTS idx_executions_recent
    ON executions (started_at DESC);
"""


def get_conn(path: Optional[str] = None) -> sqlite3.Connection:
    """Conexao por thread. WAL permite leitores concorrentes."""
    db_path = path or DEFAULT_DB_PATH
    key = "conn_" + db_path
    conn = getattr(_local, key, None)
    if conn is None:
        conn = sqlite3.connect(db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA foreign_keys = ON")
        setattr(_local, key, conn)
    return conn


def init_db(path: Optional[str] = None) -> None:
    conn = get_conn(path)
    conn.executescript(SCHEMA)
    conn.commit()


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {k: row[k] for k in row.keys()}


# --------------------------------------------------------------------------
# devices
# --------------------------------------------------------------------------

def create_device(
    name: str,
    host: str,
    port: int,
    site: Optional[str] = None,
    wake_sequence: str = "!",
    timeout_s: float = 5.0,
    enabled: bool = True,
    path: Optional[str] = None,
) -> int:
    conn = get_conn(path)
    cur = conn.execute(
        "INSERT INTO devices (name, host, port, site, wake_sequence, timeout_s,"
        " enabled, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (name, host, port, site, wake_sequence, timeout_s,
         1 if enabled else 0, time.time()),
    )
    conn.commit()
    return int(cur.lastrowid)


def list_devices(path: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_conn(path)
    rows = conn.execute("SELECT * FROM devices ORDER BY name").fetchall()
    return [_row_to_dict(r) for r in rows]


def get_device(device_id: int, path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    conn = get_conn(path)
    row = conn.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    return _row_to_dict(row) if row else None


def update_device(device_id: int, path: Optional[str] = None, **fields: Any) -> bool:
    allowed = {"name", "host", "port", "site", "wake_sequence", "timeout_s", "enabled"}
    sets, values = [], []
    for k, v in fields.items():
        if k in allowed:
            sets.append("%s = ?" % k)
            values.append(int(v) if k == "enabled" else v)
    if not sets:
        return False
    values.append(device_id)
    conn = get_conn(path)
    cur = conn.execute(
        "UPDATE devices SET %s WHERE id = ?" % ", ".join(sets), values)
    conn.commit()
    return cur.rowcount > 0


def delete_device(device_id: int, path: Optional[str] = None) -> bool:
    conn = get_conn(path)
    cur = conn.execute("DELETE FROM devices WHERE id = ?", (device_id,))
    conn.commit()
    return cur.rowcount > 0


# --------------------------------------------------------------------------
# commands + parse rules
# --------------------------------------------------------------------------

def create_command(
    name: str,
    payload: str,
    measurement: str,
    rules: Optional[List[Dict[str, Any]]] = None,
    send_count: int = 1,
    send_delay_ms: int = 400,
    wake_delay_ms: int = 1000,
    series_label: Optional[str] = None,
    series_values: Optional[List[str]] = None,
    interval_s: int = 60,
    enabled: bool = True,
    path: Optional[str] = None,
) -> int:
    conn = get_conn(path)
    cur = conn.execute(
        "INSERT INTO commands (name, payload, measurement, send_count,"
        " send_delay_ms, wake_delay_ms, series_label, series_values,"
        " interval_s, enabled, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (name, payload, measurement, send_count, send_delay_ms, wake_delay_ms,
         series_label, json.dumps(series_values or []), interval_s,
         1 if enabled else 0, time.time()),
    )
    command_id = int(cur.lastrowid)
    for i, rule in enumerate(rules or []):
        conn.execute(
            "INSERT INTO parse_rules (command_id, match_prefix, field_name,"
            " value_type, strip_suffix, sort_order) VALUES (?,?,?,?,?,?)",
            (command_id, rule["match_prefix"], rule["field_name"],
             rule.get("value_type", "float"), rule.get("strip_suffix"),
             rule.get("sort_order", i)),
        )
    conn.commit()
    return command_id


def get_command(command_id: int, path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    conn = get_conn(path)
    row = conn.execute("SELECT * FROM commands WHERE id = ?", (command_id,)).fetchone()
    if not row:
        return None
    cmd = _row_to_dict(row)
    cmd["series_values"] = json.loads(cmd["series_values"] or "[]")
    cmd["rules"] = get_rules(command_id, path)
    return cmd


def list_commands(path: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_conn(path)
    rows = conn.execute("SELECT * FROM commands ORDER BY name").fetchall()
    out = []
    for r in rows:
        cmd = _row_to_dict(r)
        cmd["series_values"] = json.loads(cmd["series_values"] or "[]")
        cmd["rules"] = get_rules(int(cmd["id"]), path)
        out.append(cmd)
    return out


def get_rules(command_id: int, path: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_conn(path)
    rows = conn.execute(
        "SELECT * FROM parse_rules WHERE command_id = ?"
        " ORDER BY sort_order, id", (command_id,)).fetchall()
    return [_row_to_dict(r) for r in rows]


def replace_rules(command_id: int, rules: List[Dict[str, Any]],
                  path: Optional[str] = None) -> None:
    conn = get_conn(path)
    conn.execute("DELETE FROM parse_rules WHERE command_id = ?", (command_id,))
    for i, rule in enumerate(rules):
        conn.execute(
            "INSERT INTO parse_rules (command_id, match_prefix, field_name,"
            " value_type, strip_suffix, sort_order) VALUES (?,?,?,?,?,?)",
            (command_id, rule["match_prefix"], rule["field_name"],
             rule.get("value_type", "float"), rule.get("strip_suffix"),
             rule.get("sort_order", i)),
        )
    conn.commit()


def update_command(command_id: int, path: Optional[str] = None, **fields: Any) -> bool:
    allowed = {"name", "payload", "measurement", "send_count", "send_delay_ms",
               "wake_delay_ms", "series_label", "interval_s", "enabled"}
    sets, values = [], []
    for k, v in fields.items():
        if k in allowed:
            sets.append("%s = ?" % k)
            values.append(int(v) if k == "enabled" else v)
    if "series_values" in fields:
        sets.append("series_values = ?")
        values.append(json.dumps(fields["series_values"]))
    if not sets:
        return False
    values.append(command_id)
    conn = get_conn(path)
    cur = conn.execute(
        "UPDATE commands SET %s WHERE id = ?" % ", ".join(sets), values)
    conn.commit()
    return cur.rowcount > 0


def delete_command(command_id: int, path: Optional[str] = None) -> bool:
    conn = get_conn(path)
    cur = conn.execute("DELETE FROM commands WHERE id = ?", (command_id,))
    conn.commit()
    return cur.rowcount > 0


# --------------------------------------------------------------------------
# vinculo device <-> command
# --------------------------------------------------------------------------

def bind(device_id: int, command_id: int, path: Optional[str] = None) -> None:
    conn = get_conn(path)
    conn.execute(
        "INSERT OR IGNORE INTO device_commands (device_id, command_id)"
        " VALUES (?,?)", (device_id, command_id))
    conn.commit()


def unbind(device_id: int, command_id: int, path: Optional[str] = None) -> None:
    conn = get_conn(path)
    conn.execute(
        "DELETE FROM device_commands WHERE device_id = ? AND command_id = ?",
        (device_id, command_id))
    conn.commit()


def list_bindings(path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Pares (device, command) ativos, para o coletor agendar."""
    conn = get_conn(path)
    rows = conn.execute(
        "SELECT dc.device_id, dc.command_id, c.interval_s"
        " FROM device_commands dc"
        " JOIN devices  d ON d.id = dc.device_id"
        " JOIN commands c ON c.id = dc.command_id"
        " WHERE d.enabled = 1 AND c.enabled = 1").fetchall()
    return [_row_to_dict(r) for r in rows]


# --------------------------------------------------------------------------
# samples
# --------------------------------------------------------------------------

def insert_samples(device_id: int, command_id: int, ts_ns: int,
                   series: Dict[str, Dict[str, Any]],
                   path: Optional[str] = None) -> int:
    """Grava um dict {series_value: {field: valor}}. Retorna nº de pontos."""
    conn = get_conn(path)
    now = time.time()
    count = 0
    for series_value, fields in series.items():
        if not fields:
            continue
        conn.execute(
            "INSERT INTO samples (device_id, command_id, series_value, ts_ns,"
            " fields_json, created_at) VALUES (?,?,?,?,?,?)",
            (device_id, command_id, series_value, ts_ns,
             json.dumps(fields, sort_keys=True), now),
        )
        count += 1
    conn.commit()
    return count


def latest_samples(path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Amostra mais recente por (device, command, series). Base dos exporters."""
    conn = get_conn(path)
    rows = conn.execute(
        "SELECT s.*, d.name AS device_name, d.host, d.port, d.site,"
        "       c.name AS command_name, c.measurement, c.series_label"
        " FROM samples s"
        " JOIN devices  d ON d.id = s.device_id"
        " JOIN commands c ON c.id = s.command_id"
        " JOIN (SELECT device_id, command_id, series_value,"
        "              MAX(ts_ns) AS max_ts"
        "         FROM samples"
        "        GROUP BY device_id, command_id, series_value) m"
        "   ON m.device_id = s.device_id"
        "  AND m.command_id = s.command_id"
        "  AND IFNULL(m.series_value,'') = IFNULL(s.series_value,'')"
        "  AND m.max_ts = s.ts_ns"
        " ORDER BY d.name, c.name, s.series_value").fetchall()
    out = []
    for r in rows:
        d = _row_to_dict(r)
        d["fields"] = json.loads(d.pop("fields_json"))
        out.append(d)
    return out


def query_samples(device_id: Optional[int] = None,
                  command_id: Optional[int] = None,
                  since_ns: Optional[int] = None,
                  limit: int = 500,
                  path: Optional[str] = None) -> List[Dict[str, Any]]:
    sql = ["SELECT s.*, d.name AS device_name, c.name AS command_name,"
           " c.measurement FROM samples s"
           " JOIN devices d ON d.id = s.device_id"
           " JOIN commands c ON c.id = s.command_id WHERE 1=1"]
    args: List[Any] = []
    if device_id is not None:
        sql.append("AND s.device_id = ?")
        args.append(device_id)
    if command_id is not None:
        sql.append("AND s.command_id = ?")
        args.append(command_id)
    if since_ns is not None:
        sql.append("AND s.ts_ns >= ?")
        args.append(since_ns)
    sql.append("ORDER BY s.ts_ns DESC LIMIT ?")
    args.append(max(1, min(limit, 5000)))

    conn = get_conn(path)
    rows = conn.execute(" ".join(sql), args).fetchall()
    out = []
    for r in rows:
        d = _row_to_dict(r)
        d["fields"] = json.loads(d.pop("fields_json"))
        out.append(d)
    return out


def prune_samples(keep_per_series: int = 2000, path: Optional[str] = None) -> int:
    """Retencao simples: mantem as N amostras mais recentes por serie."""
    conn = get_conn(path)
    cur = conn.execute(
        "DELETE FROM samples WHERE id NOT IN ("
        "  SELECT id FROM ("
        "    SELECT id, ROW_NUMBER() OVER ("
        "      PARTITION BY device_id, command_id, series_value"
        "      ORDER BY ts_ns DESC) AS rn"
        "    FROM samples) WHERE rn <= ?)", (keep_per_series,))
    conn.commit()
    return cur.rowcount


# --------------------------------------------------------------------------
# executions (auto-telemetria)
# --------------------------------------------------------------------------

def record_execution(device_id: Optional[int], command_id: Optional[int],
                     started_at: float, duration_ms: int, status: str,
                     bytes_read: int = 0, points: int = 0, attempts: int = 1,
                     error: Optional[str] = None,
                     path: Optional[str] = None) -> int:
    conn = get_conn(path)
    cur = conn.execute(
        "INSERT INTO executions (device_id, command_id, started_at,"
        " duration_ms, status, bytes_read, points, attempts, error)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (device_id, command_id, started_at, duration_ms, status,
         bytes_read, points, attempts, error),
    )
    conn.commit()
    return int(cur.lastrowid)


def list_executions(limit: int = 100, path: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_conn(path)
    rows = conn.execute(
        "SELECT e.*, d.name AS device_name, c.name AS command_name"
        " FROM executions e"
        " LEFT JOIN devices  d ON d.id = e.device_id"
        " LEFT JOIN commands c ON c.id = e.command_id"
        " ORDER BY e.started_at DESC LIMIT ?",
        (max(1, min(limit, 1000)),)).fetchall()
    return [_row_to_dict(r) for r in rows]


def execution_stats(path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Agregado por (device, command, status) para o /metrics."""
    conn = get_conn(path)
    rows = conn.execute(
        "SELECT e.device_id, e.command_id, e.status, COUNT(*) AS n,"
        "       d.name AS device_name, c.name AS command_name,"
        "       MAX(e.started_at) AS last_at"
        " FROM executions e"
        " LEFT JOIN devices  d ON d.id = e.device_id"
        " LEFT JOIN commands c ON c.id = e.command_id"
        " GROUP BY e.device_id, e.command_id, e.status").fetchall()
    return [_row_to_dict(r) for r in rows]
