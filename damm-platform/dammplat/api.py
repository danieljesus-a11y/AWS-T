"""Servidor HTTP (stdlib) -- API REST + UI + exporters.

Rotas
-----
GET    /                            UI web
GET    /health                      liveness
GET    /api/devices                 lista dispositivos
POST   /api/devices                 cria dispositivo
PUT    /api/devices/<id>            atualiza
DELETE /api/devices/<id>            remove
GET    /api/commands                lista comandos + regras
POST   /api/commands                cria comando + regras
PUT    /api/commands/<id>           atualiza (regras inclusive)
DELETE /api/commands/<id>           remove
POST   /api/commands/<id>/preview   testa regras contra texto colado
POST   /api/bind                    vincula device <-> command
POST   /api/unbind                  desvincula
POST   /api/execute                 executa ad-hoc (device + command|payload)
GET    /api/samples                 consulta amostras (JSON)
GET    /api/executions              historico de execucoes (JSON)
GET    /metrics                      exposicao Prometheus
GET    /influx                       exposicao Influx Line Protocol
"""

from __future__ import annotations

import json
import logging
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from . import collector, db, driver, exporters, parser

log = logging.getLogger("dammplat.api")

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
MAX_BODY = 1024 * 256


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


# --------------------------------------------------------------------------
# roteador
# --------------------------------------------------------------------------

Handler = Callable[..., Any]
_ROUTES: List[Tuple[str, re.Pattern, Handler]] = []


def route(method: str, pattern: str):
    def decorator(fn: Handler) -> Handler:
        _ROUTES.append((method, re.compile("^%s$" % pattern), fn))
        return fn
    return decorator


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def _require(body: Dict[str, Any], *keys: str) -> None:
    missing = [k for k in keys if body.get(k) in (None, "")]
    if missing:
        raise ApiError(400, "campos obrigatorios ausentes: %s"
                       % ", ".join(missing))


def _int_param(query: Dict[str, List[str]], name: str) -> Optional[int]:
    raw = (query.get(name) or [None])[0]
    if raw in (None, ""):
        return None
    try:
        return int(raw)
    except ValueError:
        raise ApiError(400, "parametro '%s' deve ser inteiro" % name)


# --------------------------------------------------------------------------
# devices
# --------------------------------------------------------------------------

@route("GET", r"/api/devices")
def _list_devices(ctx):
    return {"devices": db.list_devices(path=ctx["db_path"])}


@route("POST", r"/api/devices")
def _create_device(ctx):
    body = ctx["body"]
    _require(body, "name", "host", "port")
    device_id = db.create_device(
        name=str(body["name"]).strip(),
        host=str(body["host"]).strip(),
        port=int(body["port"]),
        site=body.get("site"),
        wake_sequence=body.get("wake_sequence", "!"),
        timeout_s=float(body.get("timeout_s", 5.0)),
        enabled=bool(body.get("enabled", True)),
        path=ctx["db_path"],
    )
    return {"id": device_id}, 201


@route("PUT", r"/api/devices/(\d+)")
def _update_device(ctx, device_id):
    ok = db.update_device(int(device_id), path=ctx["db_path"], **ctx["body"])
    if not ok:
        raise ApiError(404, "dispositivo nao encontrado ou nada a atualizar")
    return {"updated": True}


@route("DELETE", r"/api/devices/(\d+)")
def _delete_device(ctx, device_id):
    if not db.delete_device(int(device_id), path=ctx["db_path"]):
        raise ApiError(404, "dispositivo nao encontrado")
    return {"deleted": True}


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------

@route("GET", r"/api/commands")
def _list_commands(ctx):
    return {"commands": db.list_commands(path=ctx["db_path"])}


@route("POST", r"/api/commands")
def _create_command(ctx):
    body = ctx["body"]
    _require(body, "name", "payload", "measurement")

    try:
        driver.sanitize_payload(str(body["payload"]))
    except driver.DriverError as exc:
        raise ApiError(400, "payload invalido: %s" % exc)

    rules = body.get("rules") or []
    errors = parser.validate_rules(rules)
    if errors:
        raise ApiError(400, "regras invalidas: %s" % "; ".join(errors))

    command_id = db.create_command(
        name=str(body["name"]).strip(),
        payload=str(body["payload"]),
        measurement=str(body["measurement"]).strip(),
        rules=rules,
        send_count=int(body.get("send_count", 1)),
        send_delay_ms=int(body.get("send_delay_ms", 400)),
        wake_delay_ms=int(body.get("wake_delay_ms", 1000)),
        series_label=body.get("series_label"),
        series_values=body.get("series_values") or [],
        interval_s=int(body.get("interval_s", 60)),
        enabled=bool(body.get("enabled", True)),
        path=ctx["db_path"],
    )
    return {"id": command_id}, 201


@route("PUT", r"/api/commands/(\d+)")
def _update_command(ctx, command_id):
    body = dict(ctx["body"])
    rules = body.pop("rules", None)

    if "payload" in body:
        try:
            driver.sanitize_payload(str(body["payload"]))
        except driver.DriverError as exc:
            raise ApiError(400, "payload invalido: %s" % exc)

    if rules is not None:
        errors = parser.validate_rules(rules)
        if errors:
            raise ApiError(400, "regras invalidas: %s" % "; ".join(errors))
        db.replace_rules(int(command_id), rules, path=ctx["db_path"])

    if body:
        db.update_command(int(command_id), path=ctx["db_path"], **body)

    if not db.get_command(int(command_id), path=ctx["db_path"]):
        raise ApiError(404, "comando nao encontrado")
    return {"updated": True}


@route("DELETE", r"/api/commands/(\d+)")
def _delete_command(ctx, command_id):
    if not db.delete_command(int(command_id), path=ctx["db_path"]):
        raise ApiError(404, "comando nao encontrado")
    return {"deleted": True}


@route("POST", r"/api/commands/(\d+)/preview")
def _preview_command(ctx, command_id):
    """Testa as regras contra um texto colado -- SEM tocar no radio.

    E o caminho seguro para desenvolver uma regra nova: cole a saida real
    do equipamento e veja exatamente o que seria extraido.
    """
    command = db.get_command(int(command_id), path=ctx["db_path"])
    if not command:
        raise ApiError(404, "comando nao encontrado")

    body = ctx["body"]
    text = body.get("raw") or body.get("text") or ""
    if not text.strip():
        raise ApiError(400, "informe 'raw' com a saida bruta do equipamento")

    rules = body.get("rules")
    if rules is not None:
        errors = parser.validate_rules(rules)
        if errors:
            raise ApiError(400, "regras invalidas: %s" % "; ".join(errors))
    else:
        rules = command["rules"]

    series = parser.parse(text, rules, command["series_values"])
    matched = sorted({f for fields in series.values() for f in fields})
    expected = sorted({r["field_name"] for r in rules})

    return {
        "series": series,
        "fields_matched": matched,
        "fields_missing": [f for f in expected if f not in matched],
        "lines_seen": len(parser.split_lines(text)),
    }


# --------------------------------------------------------------------------
# bindings
# --------------------------------------------------------------------------

@route("POST", r"/api/bind")
def _bind(ctx):
    body = ctx["body"]
    _require(body, "device_id", "command_id")
    db.bind(int(body["device_id"]), int(body["command_id"]), path=ctx["db_path"])
    return {"bound": True}


@route("POST", r"/api/unbind")
def _unbind(ctx):
    body = ctx["body"]
    _require(body, "device_id", "command_id")
    db.unbind(int(body["device_id"]), int(body["command_id"]), path=ctx["db_path"])
    return {"unbound": True}


# --------------------------------------------------------------------------
# execucao ad-hoc
# --------------------------------------------------------------------------

@route("POST", r"/api/execute")
def _execute(ctx):
    body = ctx["body"]
    _require(body, "device_id")

    device = db.get_device(int(body["device_id"]), path=ctx["db_path"])
    if not device:
        raise ApiError(404, "dispositivo nao encontrado")

    if body.get("command_id"):
        command = db.get_command(int(body["command_id"]), path=ctx["db_path"])
        if not command:
            raise ApiError(404, "comando nao encontrado")
    elif body.get("payload"):
        # Execucao exploratoria: envia o payload e devolve o texto bruto,
        # sem regras e sem persistir amostras.
        try:
            driver.sanitize_payload(str(body["payload"]))
        except driver.DriverError as exc:
            raise ApiError(400, "payload invalido: %s" % exc)
        command = {
            "id": 0,
            "name": "(ad-hoc)",
            "payload": str(body["payload"]),
            "measurement": "adhoc",
            "send_count": int(body.get("send_count", 1)),
            "send_delay_ms": int(body.get("send_delay_ms", 400)),
            "wake_delay_ms": int(body.get("wake_delay_ms", 1000)),
            "series_values": body.get("series_values") or [],
            "rules": [],
        }
    else:
        raise ApiError(400, "informe 'command_id' ou 'payload'")

    persist = bool(body.get("persist", bool(body.get("command_id"))))
    report = collector.run_once(device, command,
                               db_path=ctx["db_path"], persist=persist)
    return report


# --------------------------------------------------------------------------
# consulta
# --------------------------------------------------------------------------

@route("GET", r"/api/samples")
def _samples(ctx):
    q = ctx["query"]
    if (q.get("latest") or ["0"])[0] in ("1", "true", "yes"):
        return {"samples": db.latest_samples(path=ctx["db_path"])}
    return {"samples": db.query_samples(
        device_id=_int_param(q, "device_id"),
        command_id=_int_param(q, "command_id"),
        since_ns=_int_param(q, "since_ns"),
        limit=_int_param(q, "limit") or 500,
        path=ctx["db_path"],
    )}


@route("GET", r"/api/executions")
def _executions(ctx):
    limit = _int_param(ctx["query"], "limit") or 100
    return {"executions": db.list_executions(limit=limit, path=ctx["db_path"])}


@route("GET", r"/health")
def _health(ctx):
    devices = db.list_devices(path=ctx["db_path"])
    commands = db.list_commands(path=ctx["db_path"])
    return {
        "status": "ok",
        "devices": len(devices),
        "commands": len(commands),
        "bindings": len(db.list_bindings(path=ctx["db_path"])),
    }


# --------------------------------------------------------------------------
# HTTP handler
# --------------------------------------------------------------------------

class RequestHandler(BaseHTTPRequestHandler):
    server_version = "dammplat/1.0"
    protocol_version = "HTTP/1.1"

    db_path: Optional[str] = None
    auth_token: Optional[str] = None

    # ---- infra ----

    def log_message(self, fmt, *args):
        log.info("%s - %s", self.address_string(), fmt % args)

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False, default=str,
                          indent=2).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _send_text(self, status: int, text: str) -> None:
        self._send(status, text.encode("utf-8"), "text/plain; charset=utf-8")

    def _read_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > MAX_BODY:
            raise ApiError(413, "corpo da requisicao muito grande")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(400, "JSON invalido: %s" % exc)
        if not isinstance(data, dict):
            raise ApiError(400, "corpo deve ser um objeto JSON")
        return data

    def _check_auth(self) -> None:
        if not self.auth_token:
            return
        provided = self.headers.get("X-Auth-Token") or ""
        if provided != self.auth_token:
            raise ApiError(401, "token invalido ou ausente")

    # ---- verbos ----

    def do_GET(self):
        self._dispatch("GET")

    def do_HEAD(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    # ---- despacho ----

    def _dispatch(self, method: str) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        try:
            # estaticos e exporters primeiro
            if method == "GET" and path == "/":
                return self._serve_ui()
            if method == "GET" and path == "/metrics":
                self._check_auth()
                return self._send_text(200, exporters.to_prometheus(
                    db.latest_samples(path=self.db_path),
                    db.execution_stats(path=self.db_path)))
            if method == "GET" and path == "/influx":
                self._check_auth()
                return self._send_text(200, exporters.to_line_protocol(
                    db.latest_samples(path=self.db_path)))

            for route_method, pattern, fn in _ROUTES:
                if route_method != method:
                    continue
                match = pattern.match(path)
                if not match:
                    continue

                # Auth em tudo que altera estado ou fala com o radio.
                if method != "GET" or path.startswith("/api/"):
                    self._check_auth()

                ctx = {
                    "db_path": self.db_path,
                    "query": parse_qs(parsed.query),
                    "body": self._read_body() if method in ("POST", "PUT") else {},
                }
                result = fn(ctx, *match.groups())
                if isinstance(result, tuple):
                    payload, status = result
                else:
                    payload, status = result, 200
                return self._send_json(status, payload)

            raise ApiError(404, "rota nao encontrada: %s %s" % (method, path))

        except ApiError as exc:
            self._send_json(exc.status, {"error": exc.message})
        except driver.DriverError as exc:
            self._send_json(502, {"error": str(exc)})
        except Exception as exc:
            log.exception("erro nao tratado em %s %s", method, path)
            self._send_json(500, {"error": "erro interno: %s" % exc})

    def _serve_ui(self) -> None:
        index = os.path.join(WEB_DIR, "index.html")
        if not os.path.isfile(index):
            return self._send_text(404, "UI nao encontrada")
        with open(index, "rb") as fh:
            self._send(200, fh.read(), "text/html; charset=utf-8")


def build_server(host: str, port: int, db_path: Optional[str] = None,
                 auth_token: Optional[str] = None) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (RequestHandler,),
                   {"db_path": db_path, "auth_token": auth_token})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server
