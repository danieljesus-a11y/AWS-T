"""Coletor agendado.

Percorre os vinculos (device x command) habilitados e executa cada um no seu
proprio intervalo. Toda execucao -- inclusive as que falham -- e registrada
na tabela `executions`, o que elimina a falha silenciosa do script original.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Dict, Optional, Tuple

from . import db, driver, parser

log = logging.getLogger("dammplat.collector")


def run_once(device: Dict[str, Any], command: Dict[str, Any],
             db_path: Optional[str] = None,
             persist: bool = True) -> Dict[str, Any]:
    """Executa um comando contra um dispositivo.

    Retorna um relatorio com status, texto bruto e series parseadas.
    Nunca levanta excecao: o resultado sempre descreve o que aconteceu.
    """
    started = time.time()

    text, nbytes, attempts, error = driver.query_with_retry(
        host=device["host"],
        port=int(device["port"]),
        payload=command["payload"],
        attempts=2,
        wake_sequence=device.get("wake_sequence") or "",
        wake_delay_ms=int(command.get("wake_delay_ms") or 1000),
        send_count=int(command.get("send_count") or 1),
        send_delay_ms=int(command.get("send_delay_ms") or 400),
        timeout_s=float(device.get("timeout_s") or 5.0),
    )

    duration_ms = int((time.time() - started) * 1000)
    ts_ns = int(started * 1_000_000_000)

    series: Dict[str, Dict[str, Any]] = {}
    points = 0

    if error or nbytes == 0:
        status = "timeout" if (error and "conectar" not in error) else "error"
        if error == "resposta vazia":
            status = "empty"
    else:
        series = parser.parse(text, command.get("rules") or [],
                              command.get("series_values") or [])
        points = sum(1 for fields in series.values() if fields)
        if points == 0:
            status = "unparsed"
            error = ("resposta recebida (%d bytes) mas nenhuma regra casou"
                     % nbytes)
        else:
            status = "ok"

    if persist:
        if points > 0:
            db.insert_samples(int(device["id"]), int(command["id"]),
                              ts_ns, series, path=db_path)
        db.record_execution(
            device_id=int(device["id"]),
            command_id=int(command["id"]),
            started_at=started,
            duration_ms=duration_ms,
            status=status,
            bytes_read=nbytes,
            points=points,
            attempts=attempts,
            error=error,
            path=db_path,
        )

    return {
        "status": status,
        "device": device.get("name"),
        "command": command.get("name"),
        "duration_ms": duration_ms,
        "bytes_read": nbytes,
        "attempts": attempts,
        "points": points,
        "error": error,
        "ts_ns": ts_ns,
        "raw": text,
        "series": series,
    }


class Collector(threading.Thread):
    """Thread de agendamento. Um tick por segundo, granularidade suficiente."""

    daemon = True

    def __init__(self, db_path: Optional[str] = None, tick_s: float = 1.0,
                 prune_every_s: int = 3600):
        super().__init__(name="dammplat-collector")
        self.db_path = db_path
        self.tick_s = tick_s
        self.prune_every_s = prune_every_s
        self._stop = threading.Event()
        self._next_run: Dict[Tuple[int, int], float] = {}
        self._last_prune = time.time()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        log.info("coletor iniciado")
        while not self._stop.is_set():
            try:
                self._tick()
            except Exception:
                log.exception("erro no tick do coletor")
            self._stop.wait(self.tick_s)
        log.info("coletor encerrado")

    def _tick(self) -> None:
        now = time.time()

        for binding in db.list_bindings(path=self.db_path):
            key = (int(binding["device_id"]), int(binding["command_id"]))
            interval = max(5, int(binding["interval_s"] or 60))

            due = self._next_run.get(key, 0.0)
            if now < due:
                continue

            self._next_run[key] = now + interval

            device = db.get_device(key[0], path=self.db_path)
            command = db.get_command(key[1], path=self.db_path)
            if not device or not command:
                continue

            try:
                report = run_once(device, command, db_path=self.db_path)
                if report["status"] != "ok":
                    log.warning("%s/%s -> %s (%s)", device["name"],
                                command["name"], report["status"],
                                report.get("error"))
            except Exception:
                log.exception("falha ao executar %s/%s",
                              device.get("name"), command.get("name"))

        if now - self._last_prune > self.prune_every_s:
            self._last_prune = now
            try:
                removed = db.prune_samples(path=self.db_path)
                if removed:
                    log.info("retencao: %d amostras removidas", removed)
            except Exception:
                log.exception("falha na retencao")
