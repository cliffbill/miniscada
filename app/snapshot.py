"""Arma el JSON que ven la pantalla y el WebSocket."""

from __future__ import annotations

from app.logic import rate_color

DEFAULT_LABELS = {
    "cajas": "Cajas",
    "gpm": "GPM",
    "paros": "Paros",
    "tiempo_paro": "Tiempo total de paro",
    "ultimo_paro": "Tiempo de paro por orden min",
    "machine": "Máquina",
}


def _label_text(value: object, fallback: str) -> str:
    if isinstance(value, str) and value.strip():
        return value
    return fallback


def labels_from_config(cfg: dict) -> dict[str, str]:
    labels = dict(DEFAULT_LABELS)
    variables = cfg.get("variables")
    if isinstance(variables, list):
        for item in variables:
            if not isinstance(item, dict):
                continue
            key = item.get("id")
            if isinstance(key, str) and key in DEFAULT_LABELS and key != "machine":
                labels[key] = _label_text(item.get("label"), DEFAULT_LABELS[key])
    machine = cfg.get("machine")
    if isinstance(machine, dict):
        labels["machine"] = _label_text(machine.get("label"), DEFAULT_LABELS["machine"])
    return labels


def build_snapshot(raw: dict, cfg: dict) -> dict:
    green_at = cfg["thresholds"]["green_at"]
    red_below = cfg["thresholds"]["red_below"]
    has_data = bool(raw.get("has_data"))
    online = bool(raw.get("plc_online"))
    cajas = raw.get("cajas") if has_data else None
    gpm = raw.get("gpm") if has_data else None
    paros = raw.get("paros") if has_data else None
    tiempo_paro = raw.get("tiempo_paro") if has_data else None
    ultimo_paro = raw.get("ultimo_paro") if has_data else None
    machine = raw.get("machine_on") if has_data else None
    return {
        "timestamp": raw.get("timestamp"),
        "plc_online": online,
        "quality": "ok" if online else "stale",
        "has_data": has_data,
        "cajas": cajas,
        "gpm": gpm,
        "paros": paros,
        "tiempo_paro": tiempo_paro,
        "ultimo_paro": ultimo_paro,
        "machine_on": None if machine is None else bool(machine),
        "rate_color": rate_color(gpm, online, green_at, red_below),
        "thresholds": {"green_at": green_at, "red_below": red_below},
        "stop_gap_seconds": cfg["plc"]["stop_gap_seconds"],
        "demo": bool(cfg.get("demo", False)),
        "labels": labels_from_config(cfg),
    }
