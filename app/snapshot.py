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

DEFAULT_TYPES = {
    "cajas": "int32",
    "gpm": "float32",
    "paros": "uint16",
    "tiempo_paro": "int32",
    "ultimo_paro": "int32",
}

ALWAYS_RED_DEFAULT = {"tiempo_paro", "ultimo_paro"}
TYPES = {"uint16", "uint32", "int32", "float32"}

DEFAULT_VARIABLES = [
    {"id": "cajas", "label": "Cajas", "type": "int32", "always_red": False},
    {"id": "gpm", "label": "GPM", "type": "float32", "always_red": False},
    {"id": "paros", "label": "Paros", "type": "uint16", "always_red": False},
    {"id": "tiempo_paro", "label": "Tiempo total de paro", "type": "int32", "always_red": True},
    {"id": "ultimo_paro", "label": "Tiempo de paro por orden min", "type": "int32", "always_red": True},
]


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


def enabled_items(cfg: dict) -> list[dict]:
    variables = cfg.get("variables")
    if not isinstance(variables, list) or not variables:
        return [dict(item) for item in DEFAULT_VARIABLES]
    items = []
    for item in variables:
        if not isinstance(item, dict) or item.get("enabled", True) is False:
            continue
        key = item.get("id")
        if not isinstance(key, str) or not key:
            continue
        kind = item.get("type")
        if kind not in TYPES:
            kind = DEFAULT_TYPES.get(key, "int32")
        if isinstance(item.get("always_red"), bool):
            always_red = item["always_red"]
        else:
            always_red = key in ALWAYS_RED_DEFAULT
        items.append(
            {
                "id": key,
                "label": _label_text(item.get("label"), DEFAULT_LABELS.get(key, key)),
                "type": kind,
                "always_red": always_red,
            }
        )
    return items


def _reading(raw: dict, key: str):
    values = raw.get("values")
    if isinstance(values, dict) and key in values:
        return values[key]
    return raw.get(key)


def _product_view(product: dict | None) -> dict | None:
    if not isinstance(product, dict):
        return None
    code = product.get("code")
    if not isinstance(code, str) or not code.strip():
        return None
    name = product.get("name") if isinstance(product.get("name"), str) else ""
    description = product.get("description") if isinstance(product.get("description"), str) else ""
    return {"code": code.strip(), "name": name.strip(), "description": description.strip()}


def _plc_number(cfg: dict) -> int:
    plc = cfg.get("plc")
    if not isinstance(plc, dict):
        return 1
    number = plc.get("number", 1)
    if isinstance(number, bool) or not isinstance(number, int):
        return 1
    return number


def build_snapshot(raw: dict, cfg: dict, product: dict | None = None) -> dict:
    green_at = cfg["thresholds"]["green_at"]
    red_below = cfg["thresholds"]["red_below"]
    has_data = bool(raw.get("has_data"))
    online = bool(raw.get("plc_online"))
    configured = isinstance(cfg.get("variables"), list) and bool(cfg.get("variables"))
    variables = []
    for item in enabled_items(cfg):
        variables.append(
            {
                "id": item["id"],
                "label": item["label"],
                "type": item["type"],
                "value": _reading(raw, item["id"]) if has_data else None,
                "always_red": item["always_red"],
            }
        )
    by_id = {item["id"]: item["value"] for item in variables}

    def flat(key: str):
        if configured:
            return by_id.get(key)
        return _reading(raw, key) if has_data else None

    gpm = flat("gpm")
    machine = raw.get("machine_on") if has_data else None
    labels = labels_from_config(cfg)
    return {
        "timestamp": raw.get("timestamp"),
        "plc_online": online,
        "quality": "ok" if online else "stale",
        "has_data": has_data,
        "cajas": flat("cajas"),
        "gpm": gpm,
        "paros": flat("paros"),
        "tiempo_paro": flat("tiempo_paro"),
        "ultimo_paro": flat("ultimo_paro"),
        "machine_on": None if machine is None else bool(machine),
        "machine_label": labels.get("machine", DEFAULT_LABELS["machine"]),
        "rate_color": rate_color(gpm, online, green_at, red_below),
        "thresholds": {"green_at": green_at, "red_below": red_below},
        "stop_gap_seconds": cfg["plc"]["stop_gap_seconds"],
        "demo": bool(cfg.get("demo", False)),
        "labels": labels,
        "variables": variables,
        "product": _product_view(product),
        "plc_number": _plc_number(cfg),
    }
