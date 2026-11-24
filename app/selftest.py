"""Pruebas sin PLC: orden de palabras, promedio y color."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from app.config_store import ConfigError, ConfigStore
from app.decode import self_check as check_decode
from app.logic import self_check as check_logic
from app.poller import decode_block, register_span
from app.snapshot import build_snapshot


def check_block() -> list[str]:
    failures: list[str] = []
    variables = [
        {"id": "total", "address": 0, "type": "uint32"},
        {"id": "cajas_min", "address": 2, "type": "uint16"},
        {"id": "paros_min", "address": 4, "type": "uint16"},
        {"id": "paros_veces", "address": 6, "type": "uint16"},
        {"id": "minutos_turno", "address": 8, "type": "uint16"},
    ]
    # 16935 en CDAB: palabra baja 0x4227 en %MW0, palabra alta 0x0000 en %MW1.
    registers = [0x4227, 0x0000, 170, 0, 98, 0, 59, 0, 20]
    values = decode_block(registers, 0, variables, "CDAB")
    expected = {
        "total": 16935,
        "cajas_min": 170,
        "paros_min": 98,
        "paros_veces": 59,
        "minutos_turno": 20,
    }
    if values != expected:
        failures.append(f"bloque CDAB dio {values}")

    swapped = [0x0000, 0x4227, 170, 0, 98, 0, 59, 0, 20]
    abcd = decode_block(swapped, 0, variables, "ABCD")
    if abcd["total"] != 16935:
        failures.append(f"bloque ABCD dio total {abcd['total']}")

    cfg = {
        "thresholds": {"green_at": 75, "red_below": 60},
        "plc": {"stop_gap_seconds": 10},
    }
    raw = {
        "plc_online": True,
        "has_data": True,
        "timestamp": "t",
        "cajas": 120,
        "gpm": 80.5,
        "paros": 4,
        "tiempo_paro": 45,
        "ultimo_paro": 12,
        "machine_on": True,
    }
    snap = build_snapshot(raw, cfg)
    if snap["cajas"] != 120 or snap["paros"] != 4 or snap["tiempo_paro"] != 45 or snap["ultimo_paro"] != 12 or abs(snap["gpm"] - 80.5) > 0.001 or snap["machine_on"] is not True:
        failures.append(f"snapshot dio {snap}")
    if snap["rate_color"] != "green":
        failures.append(f"GPM 80.5 quedó {snap['rate_color']}")
    default_labels = snap.get("labels") or {}
    if default_labels.get("tiempo_paro") != "Tiempo total de paro" or default_labels.get("ultimo_paro") != "Tiempo de paro por orden min" or default_labels.get("cajas") != "Cajas" or default_labels.get("gpm") != "GPM" or default_labels.get("paros") != "Paros" or default_labels.get("machine") != "Máquina":
        failures.append(f"labels por defecto dieron {default_labels}")

    offline = build_snapshot({**raw, "plc_online": False}, cfg)
    if offline["rate_color"] != "neutral" or offline["quality"] != "stale" or offline["cajas"] != 120:
        failures.append("al perder el PLC las cajas se conservan y el color queda neutro")

    cold = build_snapshot(
        {
            "plc_online": False,
            "has_data": False,
            "timestamp": None,
            "cajas": None,
            "gpm": None,
            "paros": None,
            "tiempo_paro": None,
            "ultimo_paro": None,
            "machine_on": None,
        },
        cfg,
    )
    if cold["cajas"] is not None or cold["gpm"] is not None or cold["paros"] is not None or cold["tiempo_paro"] is not None or cold["ultimo_paro"] is not None or cold["machine_on"] is not None or cold["plc_online"]:
        failures.append("sin PLC la foto inicial no debe inventar números")

    # %MDn y %MFn empiezan en %MWn. %MW28 paros, %MF128 GPM, %MD134 cajas,
    # %MD138 tiempo en paro, %MD140 ultimo paro (palabras 140 y 141, CDAB).
    configured = [
        {"id": "paros", "address": 28, "type": "uint16"},
        {"id": "gpm", "address": 128, "type": "float32"},
        {"id": "cajas", "address": 134, "type": "int32"},
        {"id": "tiempo_paro", "address": 138, "type": "int32"},
        {"id": "ultimo_paro", "address": 140, "type": "int32"},
    ]
    start, count = register_span(configured)
    if start != 28 or count != 114:
        failures.append(f"el bloque debe cubrir %MW28 a %MW141, dio inicio {start} cantidad {count}")
    block = [0] * max(count, 114)
    block[0] = 4
    block[100] = 0x0000
    block[101] = 0x42C6
    block[106] = 99
    block[107] = 0
    block[110] = 45
    block[111] = 0
    block[112] = 12
    block[113] = 0
    live = decode_block(block, start, configured, "CDAB")
    if live.get("paros") != 4 or live.get("cajas") != 99 or live.get("tiempo_paro") != 45 or live.get("ultimo_paro") != 12 or abs(live.get("gpm", 0) - 99.0) > 0.0001:
        failures.append(f"mapa final dio {live}")
    return failures


def check_labels() -> list[str]:
    failures: list[str] = []
    cfg = {
        "thresholds": {"green_at": 75, "red_below": 60},
        "plc": {"stop_gap_seconds": 10},
        "variables": [
            {"id": "cajas", "label": "Cajas hoy"},
            {"id": "tiempo_paro", "label": "   "},
            {"id": "ultimo_paro"},
        ],
        "machine": {"label": "Línea 1"},
    }
    raw = {
        "plc_online": True,
        "has_data": True,
        "timestamp": "t",
        "cajas": 1,
        "gpm": 1.0,
        "paros": 1,
        "tiempo_paro": 1,
        "ultimo_paro": 1,
        "machine_on": False,
    }
    labels = build_snapshot(raw, cfg).get("labels") or {}
    if labels.get("cajas") != "Cajas hoy" or labels.get("gpm") != "GPM" or labels.get("paros") != "Paros" or labels.get("tiempo_paro") != "Tiempo total de paro" or labels.get("ultimo_paro") != "Tiempo de paro por orden min" or labels.get("machine") != "Línea 1":
        failures.append(f"labels configurables dieron {labels}")

    base = {
        "plc": {
            "host": "192.168.10.10",
            "port": 502,
            "unit_id": 1,
            "poll_ms": 500,
            "word_order": "CDAB",
            "stop_gap_seconds": 10,
        },
        "server": {"host": "0.0.0.0", "port": 8080},
        "thresholds": {"green_at": 20, "red_below": 15},
        "demo": False,
        "machine": {"symbol": "%M105", "address": 105, "label": "Máquina"},
        "resets": [{"id": "cajas", "name": "Contador de cajas", "symbol": "%M39", "address": 39}],
        "show_promedio": False,
        "plant": "linea-1",
        "variables": [
            {
                "id": "tiempo_paro",
                "name": "Tiempo en paro",
                "label": "Tiempo total de paro",
                "symbol": "%MD138",
                "address": 138,
                "type": "int32",
            },
            {
                "id": "ultimo_paro",
                "name": "Ultimo paro",
                "label": "Tiempo de paro por orden min",
                "symbol": "%MD140",
                "address": 140,
                "type": "int32",
            },
        ],
    }
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "config.json"
        path.write_text(json.dumps(base), encoding="utf-8")
        store = ConfigStore(path)
        store.update_settings(30, 10, 12, False, False)
        saved = json.loads(path.read_text(encoding="utf-8"))
        saved_labels = {item["id"]: item.get("label") for item in saved["variables"]}
        if saved_labels.get("tiempo_paro") != "Tiempo total de paro" or saved_labels.get("ultimo_paro") != "Tiempo de paro por orden min" or saved["machine"].get("label") != "Máquina" or saved.get("plant") != "linea-1" or saved["plc"]["host"] != "192.168.10.10" or saved["demo"] is not False:
            failures.append(f"guardar ajustes no conservó la config: {saved}")

        missing = json.loads(json.dumps(base))
        del missing["machine"]["label"]
        for item in missing["variables"]:
            del item["label"]
        path.write_text(json.dumps(missing), encoding="utf-8")
        try:
            ConfigStore(path)
        except ConfigError as exc:
            failures.append(f"config sin label fue rechazada: {exc}")

        empty = json.loads(json.dumps(base))
        empty["variables"][0]["label"] = ""
        path.write_text(json.dumps(empty), encoding="utf-8")
        try:
            ConfigStore(path)
        except ConfigError:
            pass
        else:
            failures.append("label vacío fue aceptado")

        blank = json.loads(json.dumps(base))
        blank["machine"]["label"] = "  "
        path.write_text(json.dumps(blank), encoding="utf-8")
        try:
            ConfigStore(path)
        except ConfigError:
            pass
        else:
            failures.append("label en blanco fue aceptado")
    return failures


def main() -> None:
    failures = check_decode() + check_logic() + check_block() + check_labels()
    if failures:
        for item in failures:
            print("FAIL", item)
        raise SystemExit(1)
    print("OK")


if __name__ == "__main__":
    main()
