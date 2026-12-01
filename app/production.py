"""Cierre de producción: una fila y, solo si se guardó, el ciclo de reset."""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Callable

from app.snapshot import build_snapshot

_close_lock = threading.Lock()


class ProductionError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def close_production(repo, raw: dict, cfg: dict, pulse: Callable[[list[int]], None]) -> int:
    """Guarda el cierre y después pulsa cada reset configurado.

    Si el PLC está fuera de línea, no inserta ni pulsa. Si el insert falla,
    no pulsa. Dos cierres a la vez quedan en serie: una fila y un ciclo.
    """
    with _close_lock:
        run = repo.get_open_run()
        if run is None:
            raise ProductionError("No hay una producción abierta.")
        if cfg.get("demo"):
            raise ProductionError("En simulación no se escribe al PLC.", 400)
        if not raw.get("plc_online"):
            raise ProductionError("El PLC está fuera de línea. No se guardó el cierre ni se envió el reset.")
        if not raw.get("has_data"):
            raise ProductionError("No hay lecturas del PLC. No se guardó el cierre ni se envió el reset.")

        row_id = run.get("close_id")
        if row_id is None:
            machine = raw.get("machine_on")
            if machine is not None:
                machine = bool(machine)
            row_id = repo.insert_close(
                plc_number=_plc_number(cfg),
                plc_ip=str(cfg["plc"]["host"]),
                product_code=run["code"],
                product_name=run.get("name") or "",
                product_description=run.get("description") or "",
                machine_on=machine,
                variables=_capture(raw, cfg),
            )

        try:
            repo.set_reset_at(int(row_id), _now())
        except Exception as exc:
            raise ProductionError("El cierre quedó guardado, pero no se inició el reset.", 500) from exc

        addresses = [int(item["address"]) for item in cfg.get("resets") or []]
        try:
            if addresses:
                pulse(addresses)
        except TimeoutError as exc:
            raise ProductionError("El cierre quedó guardado, pero el PLC no confirmó el reset.", 504) from exc
        except Exception as exc:
            raise ProductionError("El cierre quedó guardado, pero el reset no se completó.", 502) from exc

        repo.clear_open_run()
        return int(row_id)


def _capture(raw: dict, cfg: dict) -> list[dict]:
    captured = []
    for item in build_snapshot(raw, cfg).get("variables") or []:
        captured.append(
            {
                "id": item["id"],
                "label": item["label"],
                "type": item.get("type") or "",
                "value": _json_value(item.get("value")),
            }
        )
    return captured


def _json_value(value: object):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return value
    return None


def _plc_number(cfg: dict) -> int:
    plc = cfg.get("plc")
    if not isinstance(plc, dict):
        return 1
    number = plc.get("number", 1)
    if isinstance(number, bool) or not isinstance(number, int):
        return 1
    return number


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")
