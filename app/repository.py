"""Único acceso a SQLite. Las pantallas no importan sqlite3."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

_ID_SQL = """
CREATE TABLE IF NOT EXISTS open_run (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    started_at TEXT NOT NULL,
    close_id INTEGER
)
"""

_CLOSE_SQL = """
CREATE TABLE IF NOT EXISTS production_close (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plc_number INTEGER NOT NULL,
    plc_ip TEXT NOT NULL,
    entered_at TEXT NOT NULL,
    reset_at TEXT,
    product_code TEXT NOT NULL,
    product_name TEXT NOT NULL,
    product_description TEXT NOT NULL,
    machine_on INTEGER,
    variables_json TEXT NOT NULL
)
"""


class RepositoryError(Exception):
    pass


class Repository:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._session() as conn:
            conn.execute(_ID_SQL)
            conn.execute(_CLOSE_SQL)
            conn.execute("CREATE INDEX IF NOT EXISTS ix_close_entered ON production_close(entered_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS ix_close_product ON production_close(product_code)")
            conn.execute("CREATE INDEX IF NOT EXISTS ix_close_plc ON production_close(plc_number)")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    @contextmanager
    def _session(self):
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def checkpoint(self) -> None:
        with self._lock:
            with self._session() as conn:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def get_open_run(self) -> dict | None:
        with self._lock:
            with self._session() as conn:
                row = conn.execute(
                    "SELECT code, name, description, started_at, close_id FROM open_run WHERE id = 1"
                ).fetchone()
        if row is None:
            return None
        return {
            "code": row["code"],
            "name": row["name"],
            "description": row["description"],
            "started_at": row["started_at"],
            "close_id": row["close_id"],
        }

    def start_run(self, code: str, name: str, description: str) -> dict:
        code = (code or "").strip()
        name = (name or "").strip()
        description = (description or "").strip()
        if not code:
            raise RepositoryError("El código de producto es obligatorio.")
        if len(code) > 80 or len(name) > 120 or len(description) > 500:
            raise RepositoryError("El texto del producto es demasiado largo.")
        started = _now()
        with self._lock:
            with self._session() as conn:
                existing = conn.execute("SELECT 1 FROM open_run WHERE id = 1").fetchone()
                if existing is not None:
                    raise RepositoryError("Ya hay una producción abierta. Ciérrela antes de iniciar otra.")
                conn.execute(
                    "INSERT INTO open_run (id, code, name, description, started_at, close_id) VALUES (1, ?, ?, ?, ?, NULL)",
                    (code, name, description, started),
                )
        opened = self.get_open_run()
        if opened is None:
            raise RepositoryError("No se pudo guardar el producto.")
        return opened

    def insert_close(
        self,
        *,
        plc_number: int,
        plc_ip: str,
        product_code: str,
        product_name: str,
        product_description: str,
        machine_on: bool | None,
        variables: list[dict],
        entered_at: str | None = None,
    ) -> int:
        entered = entered_at or _now()
        payload = json.dumps(list(variables), ensure_ascii=False)
        machine = None if machine_on is None else (1 if machine_on else 0)
        with self._lock:
            with self._session() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO production_close (
                        plc_number, plc_ip, entered_at, reset_at,
                        product_code, product_name, product_description,
                        machine_on, variables_json
                    ) VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(plc_number),
                        str(plc_ip),
                        entered,
                        product_code,
                        product_name or "",
                        product_description or "",
                        machine,
                        payload,
                    ),
                )
                row_id = int(cursor.lastrowid)
                conn.execute("UPDATE open_run SET close_id = ? WHERE id = 1", (row_id,))
        return row_id

    def set_reset_at(self, row_id: int, reset_at: str) -> None:
        with self._lock:
            with self._session() as conn:
                conn.execute(
                    "UPDATE production_close SET reset_at = ? WHERE id = ?",
                    (reset_at, int(row_id)),
                )

    def clear_open_run(self) -> None:
        with self._lock:
            with self._session() as conn:
                conn.execute("DELETE FROM open_run WHERE id = 1")

    def count_closes(self) -> int:
        with self._lock:
            with self._session() as conn:
                row = conn.execute("SELECT COUNT(*) AS n FROM production_close").fetchone()
        return int(row["n"])

    def search(self, date_from: str = "", date_to: str = "", product: str = "", plc: str = "") -> dict:
        start = _parse_day(date_from, "La fecha desde")
        end = _parse_day(date_to, "La fecha hasta")
        code = (product or "").strip()
        number = _parse_plc(plc)
        sql = "SELECT * FROM production_close WHERE 1 = 1"
        args: list[object] = []
        if start:
            sql += " AND entered_at >= ?"
            args.append(start + "T00:00:00")
        if end:
            next_day = datetime.strptime(end, "%Y-%m-%d") + timedelta(days=1)
            sql += " AND entered_at < ?"
            args.append(next_day.strftime("%Y-%m-%d") + "T00:00:00")
        if code:
            sql += " AND product_code = ? COLLATE NOCASE"
            args.append(code)
        if number is not None:
            sql += " AND plc_number = ?"
            args.append(number)
        sql += " ORDER BY entered_at, id"
        with self._lock:
            with self._session() as conn:
                found = conn.execute(sql, args).fetchall()
        rows = [_close_row(row) for row in found]
        return {"rows": rows, "summary": summarize(rows)}

    def to_csv(self, rows: list[dict]) -> str:
        ids: list[str] = []
        labels: dict[str, str] = {}
        for row in rows:
            for item in row.get("variables") or []:
                ident = item.get("id")
                if not isinstance(ident, str) or ident in labels:
                    continue
                ids.append(ident)
                labels[ident] = str(item.get("label") or ident)
        headers = [
            "numero_plc",
            "ip_plc",
            "ingresado",
            "reset",
            "codigo",
            "nombre",
            "descripcion",
            "maquina",
        ]
        used: dict[str, int] = {}
        for ident in ids:
            title = labels[ident]
            if title in used:
                used[title] += 1
                title = f"{title} ({ident})"
            else:
                used[title] = 1
            headers.append(title)
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\r\n")
        writer.writerow(headers)
        for row in rows:
            by_id = {item.get("id"): item for item in row.get("variables") or []}
            machine = row.get("machine_on")
            if machine is True:
                machine_text = "Encendida"
            elif machine is False:
                machine_text = "Apagada"
            else:
                machine_text = ""
            line: list[object] = [
                row.get("plc_number"),
                _csv_text(row.get("plc_ip")),
                row.get("entered_at") or "",
                row.get("reset_at") or "",
                _csv_text(row.get("product_code")),
                _csv_text(row.get("product_name")),
                _csv_text(row.get("product_description")),
                machine_text,
            ]
            for ident in ids:
                item = by_id.get(ident)
                value = None if item is None else item.get("value")
                line.append("" if value is None else value)
            writer.writerow(line)
        return "\ufeff" + buffer.getvalue()


def summarize(rows: list[dict]) -> list[dict]:
    groups: dict[str, dict] = {}
    order: list[str] = []
    for row in rows:
        code = str(row.get("product_code") or "")
        if code not in groups:
            groups[code] = {
                "product_code": code,
                "product_name": row.get("product_name") or "",
                "closes": 0,
                "totals": {},
            }
            order.append(code)
        group = groups[code]
        group["closes"] += 1
        group["product_name"] = row.get("product_name") or ""
        for item in row.get("variables") or []:
            ident = item.get("id")
            value = item.get("value")
            if not isinstance(ident, str) or isinstance(value, bool) or not isinstance(value, (int, float)):
                continue
            bucket = group["totals"].setdefault(
                ident,
                {
                    "id": ident,
                    "label": item.get("label") or ident,
                    "type": item.get("type") or "",
                    "total": 0,
                },
            )
            if item.get("label"):
                bucket["label"] = item["label"]
            if item.get("type"):
                bucket["type"] = item["type"]
            bucket["total"] += value
    summary = []
    for code in order:
        group = groups[code]
        totals = []
        for bucket in group["totals"].values():
            total = bucket["total"]
            if bucket.get("type") == "float32":
                total = round(float(total), 1)
            totals.append(
                {
                    "id": bucket["id"],
                    "label": bucket["label"],
                    "type": bucket["type"],
                    "total": total,
                }
            )
        summary.append(
            {
                "product_code": group["product_code"],
                "product_name": group["product_name"],
                "closes": group["closes"],
                "totals": totals,
            }
        )
    return summary


def _close_row(row: sqlite3.Row) -> dict:
    machine = row["machine_on"]
    if machine is not None:
        machine = bool(machine)
    try:
        variables = json.loads(row["variables_json"])
    except json.JSONDecodeError:
        variables = []
    if not isinstance(variables, list):
        variables = []
    return {
        "id": row["id"],
        "plc_number": row["plc_number"],
        "plc_ip": row["plc_ip"],
        "entered_at": row["entered_at"],
        "reset_at": row["reset_at"],
        "product_code": row["product_code"],
        "product_name": row["product_name"],
        "product_description": row["product_description"],
        "machine_on": machine,
        "variables": variables,
    }


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _parse_day(value: str, label: str) -> str:
    text = (value or "").strip()
    if not text:
        return ""
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError as exc:
        raise RepositoryError(f"{label} tiene que ser una fecha AAAA-MM-DD.") from exc
    return text


def _parse_plc(value: str) -> int | None:
    text = (value or "").strip()
    if not text:
        return None
    if not text.isdigit():
        raise RepositoryError("El número de PLC tiene que ser un entero.")
    return int(text)


def _csv_text(value: object) -> str:
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text
