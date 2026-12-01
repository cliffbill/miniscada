"""Pruebas sin PLC: orden de palabras, promedio y color."""

from __future__ import annotations

import json
import sqlite3
import tempfile
from pathlib import Path

from app.config_store import ConfigError, ConfigStore
from app.decode import self_check as check_decode
from app.logic import self_check as check_logic
from app.poller import decode_block, enabled_variables, register_span
from app.production import ProductionError, close_production
from app.repository import Repository, RepositoryError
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


def _line_cfg(variables: list[dict] | None = None) -> dict:
    if variables is None:
        variables = [
            {"id": "cajas", "label": "Cajas", "type": "int32", "address": 134, "enabled": True, "always_red": False},
            {"id": "gpm", "label": "GPM", "type": "float32", "address": 128, "enabled": True, "always_red": False},
            {"id": "v6", "label": "Variable 6", "type": "int32", "address": 0, "enabled": False, "always_red": False},
        ]
    return {
        "plc": {
            "host": "192.168.10.10",
            "port": 502,
            "unit_id": 1,
            "poll_ms": 500,
            "word_order": "CDAB",
            "stop_gap_seconds": 10,
            "number": 1,
        },
        "server": {"host": "0.0.0.0", "port": 8080},
        "thresholds": {"green_at": 20, "red_below": 15},
        "demo": False,
        "show_promedio": False,
        "machine": {"symbol": "%M105", "address": 105, "label": "Máquina"},
        "resets": [
            {"id": "cajas", "name": "Contador de cajas", "symbol": "%M39", "address": 39},
            {"id": "paros", "name": "Cantidad de paros", "symbol": "%M40", "address": 40},
            {"id": "tiempo_paro", "name": "Tiempo en paro", "symbol": "%M43", "address": 43},
        ],
        "variables": variables,
    }


def _variable(index: int, enabled: bool = False) -> dict:
    return {
        "id": f"v{index}",
        "label": f"Variable {index}",
        "type": "int32",
        "address": index * 2,
        "enabled": enabled,
        "always_red": False,
    }


def check_v2() -> list[str]:
    failures: list[str] = []
    cfg = _line_cfg()
    raw = {
        "plc_online": True,
        "has_data": True,
        "timestamp": "t",
        "machine_on": True,
        "values": {"cajas": 4, "gpm": 1234.5, "v6": 77},
    }
    snap = build_snapshot(raw, cfg, None)
    shown = [item["id"] for item in snap["variables"]]
    if shown != ["cajas", "gpm"] or any(item["id"] == "v6" for item in snap["variables"]):
        failures.append(f"la variable apagada sigue en la foto: {shown}")
    for item in snap["variables"]:
        if not {"id", "label", "value", "always_red"} <= set(item):
            failures.append(f"a la variable le faltan campos: {item}")
    if snap["product"] is not None or snap["machine_on"] is not True or snap["plc_number"] != 1:
        failures.append(f"máquina o producto inesperados: {snap.get('product')} {snap.get('machine_on')} {snap.get('plc_number')}")
    if abs(snap["gpm"] - 1234.5) > 0.001:
        failures.append(f"GPM dio {snap['gpm']}")

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        ten = _line_cfg([_variable(index, enabled=(index == 1)) for index in range(1, 11)])
        path = root / "diez.json"
        path.write_text(json.dumps(ten), encoding="utf-8")
        try:
            ConfigStore(path)
        except ConfigError as exc:
            failures.append(f"10 variables fueron rechazadas: {exc}")
        eleven = _line_cfg([_variable(index) for index in range(1, 12)])
        path.write_text(json.dumps(eleven), encoding="utf-8")
        try:
            ConfigStore(path)
        except ConfigError as exc:
            if "10" not in str(exc):
                failures.append(f"el tope de 10 no se explicó: {exc}")
        else:
            failures.append("se aceptaron 11 variables")

        kept = _line_cfg()
        kept["variables"][0]["enabled"] = True
        kept["variables"][0]["always_red"] = False
        kept["variables"][1]["label"] = "GPM"
        kept["plant"] = "linea-1"
        config_path = root / "config.json"
        config_path.write_text(json.dumps(kept), encoding="utf-8")
        store = ConfigStore(config_path)
        db_path = root / "datos" / "miniscada.db"
        repo = Repository(db_path)
        repo.start_run("ZX9", "Caja abierta", "sigue")
        store.update_settings(30, 10, 12, False, False)
        saved = json.loads(config_path.read_text(encoding="utf-8"))
        by_id = {item["id"]: item for item in saved["variables"]}
        if by_id["cajas"].get("enabled") is not True or by_id["cajas"].get("always_red") is not False or by_id["gpm"].get("label") != "GPM" or by_id["v6"].get("enabled") is not False or saved.get("plant") != "linea-1":
            failures.append(f"guardar ajustes borró variables: {saved['variables']}")
        again = Repository(db_path).get_open_run()
        if again is None or again["code"] != "ZX9" or again["name"] != "Caja abierta" or not db_path.is_file():
            failures.append(f"guardar ajustes no conservó el producto: {again}")

    shipped = ConfigStore(Path(__file__).resolve().parent.parent / "config.json").get()
    if shipped["plc"].get("number") != 1 or shipped["plc"].get("host") != "192.168.10.10" or shipped["demo"] is not False or shipped["thresholds"]["green_at"] != 20 or shipped["plc"]["stop_gap_seconds"] != 10:
        failures.append("config.json de entrega no conserva PLC, umbrales o simulación")
    active = enabled_variables(shipped["variables"])
    active_ids = [item["id"] for item in active]
    if active_ids != ["cajas", "gpm", "paros", "tiempo_paro", "ultimo_paro"]:
        failures.append(f"variables leídas: {active_ids}")
    start, count = register_span(active)
    if start != 28 or count != 114:
        failures.append(f"el bloque habilitado debe cubrir %MW28 a %MW141, dio {start} {count}")
    if len(shipped["variables"]) != 10 or [item["id"] for item in shipped["variables"] if not item["enabled"]] != ["v6", "v7", "v8", "v9", "v10"]:
        failures.append("las cinco casillas extra no están apagadas")
    live = build_snapshot(
        {
            "plc_online": True,
            "has_data": True,
            "timestamp": "t",
            "machine_on": False,
            "values": {"cajas": 1, "gpm": 2.0, "paros": 3, "tiempo_paro": 4, "ultimo_paro": 5, "v6": 9},
        },
        shipped,
    )
    live_ids = [item["id"] for item in live["variables"]]
    if live_ids != active_ids or any(item["id"] == "v6" for item in live["variables"]):
        failures.append(f"la foto de config.json muestra apagadas: {live_ids}")
    flags = {item["id"]: item["always_red"] for item in live["variables"]}
    if flags.get("tiempo_paro") is not True or flags.get("ultimo_paro") is not True or flags.get("cajas") is not False or flags.get("gpm") is not False:
        failures.append(f"always_red dio {flags}")

    with tempfile.TemporaryDirectory() as folder:
        db_path = Path(folder) / "miniscada.db"
        repo = Repository(db_path)
        probe = sqlite3.connect(db_path)
        try:
            mode = probe.execute("PRAGMA journal_mode").fetchone()[0]
        finally:
            probe.close()
        if str(mode).lower() != "wal":
            failures.append(f"la base no quedó en WAL: {mode}")
        repo.start_run("A1", "Caja", "azul")
        if Repository(db_path).get_open_run()["code"] != "A1":
            failures.append("la corrida abierta no sobrevive al reinicio del proceso")
        try:
            repo.start_run("B2", "", "")
        except RepositoryError:
            pass
        else:
            failures.append("se reemplazó el producto con la corrida abierta")
        row_id = repo.insert_close(
            plc_number=1,
            plc_ip="192.168.10.10",
            product_code="A1",
            product_name="Caja",
            product_description="azul",
            machine_on=True,
            variables=[
                {"id": "cajas", "label": "Cajas", "type": "int32", "value": 10},
                {"id": "gpm", "label": "GPM", "type": "float32", "value": 1234.5},
            ],
            entered_at="2026-12-01T10:00:00",
        )
        found = repo.search("2026-12-01", "2026-12-01", "a1", "1")
        rows = found["rows"]
        if len(rows) != 1:
            failures.append(f"el filtro no devolvió la fila: {rows}")
        else:
            row = rows[0]
            if row["id"] != row_id or row["plc_number"] != 1 or row["plc_ip"] != "192.168.10.10" or row["entered_at"] != "2026-12-01T10:00:00" or row["reset_at"] is not None or row["product_code"] != "A1" or row["product_name"] != "Caja" or row["product_description"] != "azul" or row["machine_on"] is not True:
                failures.append(f"la fila no regresó igual: {row}")
            saved_vars = {item["id"]: item for item in row["variables"]}
            gpm = saved_vars.get("gpm")
            if gpm is None or gpm.get("label") != "GPM" or gpm.get("type") != "float32" or abs(gpm.get("value") - 1234.5) > 0.001 or saved_vars.get("cajas", {}).get("value") != 10:
                failures.append(f"las lecturas guardadas cambiaron: {row['variables']}")
        repo.set_reset_at(row_id, "2026-12-01T10:00:02")
        marked = repo.search("2026-12-01", "2026-12-01", "A1", "1")["rows"]
        if not marked or marked[0]["reset_at"] != "2026-12-01T10:00:02":
            failures.append(f"reset_at no se guardó: {marked}")
        if repo.search("2026-11-01", "2026-11-30", "", "")["rows"]:
            failures.append("entró una fila fuera del rango")
        if repo.search("", "", "", "2")["rows"]:
            failures.append("entró una fila de otro PLC")
        summary = found["summary"]
        if len(summary) != 1 or summary[0]["closes"] != 1 or summary[0]["product_code"] != "A1":
            failures.append(f"el resumen no agrupó: {summary}")
        csv_text = repo.to_csv(marked)
        if "1234.5" not in csv_text or "A1" not in csv_text or "1,234" in csv_text:
            failures.append("el CSV no conserva el punto decimal")

        offline = Repository(Path(folder) / "offline.db")
        offline.start_run("P1", "", "")
        pulsed: list[list[int]] = []
        try:
            close_production(
                offline,
                {"plc_online": False, "has_data": True, "machine_on": True, "values": {"cajas": 3}},
                _line_cfg(),
                pulsed.append,
            )
        except ProductionError:
            pass
        else:
            failures.append("el cierre con el PLC fuera de línea fue aceptado")
        if offline.count_closes() != 0 or pulsed or offline.get_open_run() is None:
            failures.append("con el PLC fuera de línea se insertó, se pulsó o se cerró la corrida")

        simulated = Repository(Path(folder) / "demo.db")
        simulated.start_run("P9", "", "")
        demo_cfg = _line_cfg()
        demo_cfg["demo"] = True
        demo_pulses: list[list[int]] = []
        try:
            close_production(
                simulated,
                {"plc_online": True, "has_data": True, "machine_on": True, "values": {"cajas": 1}},
                demo_cfg,
                demo_pulses.append,
            )
        except ProductionError:
            pass
        else:
            failures.append("el cierre en simulación fue aceptado")
        if simulated.count_closes() != 0 or demo_pulses:
            failures.append("la simulación guardó un cierre o pulsó el PLC")

        broken = _FailInsert(Path(folder) / "fail.db")
        broken.start_run("P2", "Nombre", "")
        missed: list[list[int]] = []
        try:
            close_production(
                broken,
                {"plc_online": True, "has_data": True, "machine_on": True, "values": {"cajas": 1, "gpm": 2.0}},
                _line_cfg(),
                missed.append,
            )
        except RuntimeError:
            pass
        else:
            failures.append("un insert fallido no detuvo el cierre")
        if missed or broken.count_closes() != 0:
            failures.append("un insert fallido igual pulsó o dejó fila")

        done = Repository(Path(folder) / "close.db")
        done.start_run("P3", "Orden", "corta")
        calls: list[list[int]] = []

        def flaky(addresses: list[int]) -> None:
            calls.append(list(addresses))
            if len(calls) == 1:
                raise TimeoutError("plc")

        try:
            close_production(
                done,
                {"plc_online": True, "has_data": True, "machine_on": False, "values": {"cajas": 8, "gpm": 1234.5, "v6": 99}},
                _line_cfg(),
                flaky,
            )
        except ProductionError:
            pass
        else:
            failures.append("el primer reset fallido no avisó")
        if done.count_closes() != 1:
            failures.append(f"el primer intento no dejó una sola fila: {done.count_closes()}")
        close_production(
            done,
            {"plc_online": True, "has_data": True, "machine_on": False, "values": {"cajas": 8, "gpm": 1234.5, "v6": 99}},
            _line_cfg(),
            flaky,
        )
        if done.count_closes() != 1 or done.get_open_run() is not None:
            failures.append("el reintento duplicó la fila o dejó la corrida abierta")
        if calls != [[39, 40, 43], [39, 40, 43]]:
            failures.append(f"el ciclo de reset dio {calls}")
        closed = done.search("", "", "P3", "1")["rows"]
        if len(closed) != 1 or closed[0]["reset_at"] is None or closed[0]["machine_on"] is not False:
            failures.append(f"el cierre no guardó reset ni máquina: {closed}")
        else:
            stored = {item["id"]: item for item in closed[0]["variables"]}
            if "v6" in stored or stored.get("cajas", {}).get("value") != 8 or abs(stored.get("gpm", {}).get("value", 0) - 1234.5) > 0.001 or stored.get("gpm", {}).get("label") != "GPM":
                failures.append(f"el cierre guardó lecturas distintas: {closed[0]['variables']}")
        try:
            close_production(done, {"plc_online": True, "has_data": True}, _line_cfg(), flaky)
        except ProductionError:
            pass
        else:
            failures.append("un segundo cierre sin corrida fue aceptado")
        if done.count_closes() != 1:
            failures.append("el segundo cierre insertó otra fila")
    return failures


class _FailInsert(Repository):
    def insert_close(self, **kwargs):
        raise RuntimeError("disco")


def main() -> None:
    failures = check_decode() + check_logic() + check_block() + check_labels() + check_v2()
    if failures:
        for item in failures:
            print("FAIL", item)
        raise SystemExit(1)
    print("OK")


if __name__ == "__main__":
    main()
