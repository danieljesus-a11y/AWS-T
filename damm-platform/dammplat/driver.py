"""Cliente TCP para radios DAMM.

Replica a sequencia do script PowerShell original:
  1. conecta
  2. envia a sequencia de "wake" ("!") e aguarda
  3. envia o payload N vezes (o radio costuma ignorar o primeiro envio)
  4. le em blocos ate a linha ficar ociosa
  5. decodifica ASCII

IMPORTANTE (seguranca): o "comando" aqui e um *payload de protocolo do
equipamento* enviado por socket TCP. Nunca e passado para um shell, nunca
vira subprocess. O destino e sempre um dispositivo previamente cadastrado
(allowlist) -- nao existe caminho para host arbitrario.
"""

from __future__ import annotations

import re
import socket
import time
from typing import Optional, Tuple

# Somente ASCII imprimivel + CR/LF/TAB. Bloqueia injecao de bytes de
# controle que poderiam confundir o parser serial do equipamento.
_ALLOWED_PAYLOAD = re.compile(r"^[\x20-\x7E\r\n\t]*$")

MAX_PAYLOAD_LEN = 512
MAX_RESPONSE_BYTES = 1024 * 1024  # 1 MiB de teto por leitura


class DriverError(Exception):
    """Falha de transporte ou payload invalido."""


def sanitize_payload(payload: str) -> str:
    """Valida e normaliza o payload. Levanta DriverError se suspeito."""
    if payload is None:
        raise DriverError("payload vazio")

    text = payload.strip()
    if not text:
        raise DriverError("payload vazio")

    if len(text) > MAX_PAYLOAD_LEN:
        raise DriverError(
            "payload excede %d caracteres" % MAX_PAYLOAD_LEN)

    if not _ALLOWED_PAYLOAD.match(text):
        raise DriverError(
            "payload contem bytes de controle nao permitidos")

    return text


def _terminate(text: str) -> bytes:
    """Garante terminador CRLF, sem duplicar."""
    body = text.rstrip("\r\n")
    return (body + "\r\n").encode("ascii", errors="replace")


def query(
    host: str,
    port: int,
    payload: str,
    wake_sequence: str = "!",
    wake_delay_ms: int = 1000,
    send_count: int = 1,
    send_delay_ms: int = 400,
    timeout_s: float = 5.0,
    idle_ms: int = 300,
) -> Tuple[str, int]:
    """Executa uma consulta e retorna (texto_resposta, bytes_lidos).

    A leitura termina quando o socket fica `idle_ms` sem novos dados --
    equivalente ao `$stream.DataAvailable` do script, mas sem a condicao
    de corrida do polling com sleep fixo.
    """
    clean = sanitize_payload(payload)

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout_s)

    chunks = bytearray()
    try:
        try:
            sock.connect((host, int(port)))
        except (socket.timeout, OSError) as exc:
            raise DriverError("falha ao conectar em %s:%s -- %s"
                              % (host, port, exc))

        # 1) acorda o radio
        if wake_sequence:
            try:
                sock.sendall(_terminate(sanitize_payload(wake_sequence)))
            except OSError as exc:
                raise DriverError("falha ao enviar wake -- %s" % exc)
            time.sleep(max(0, wake_delay_ms) / 1000.0)

        # 2) envia o payload N vezes
        for i in range(max(1, send_count)):
            try:
                sock.sendall(_terminate(clean))
            except OSError as exc:
                raise DriverError("falha ao enviar payload -- %s" % exc)
            if i < send_count - 1:
                time.sleep(max(0, send_delay_ms) / 1000.0)

        time.sleep(max(0, send_delay_ms) / 1000.0)

        # 3) le ate ficar ocioso
        sock.settimeout(max(0.05, idle_ms / 1000.0))
        deadline = time.time() + timeout_s

        while time.time() < deadline:
            try:
                data = sock.recv(4096)
            except socket.timeout:
                break            # ocioso -> fim da resposta
            except OSError:
                break            # fim abrupto -> usa o que tiver
            if not data:
                break
            chunks.extend(data)
            if len(chunks) >= MAX_RESPONSE_BYTES:
                break
    finally:
        try:
            sock.close()
        except OSError:
            pass

    text = chunks.decode("ascii", errors="replace")
    return text, len(chunks)


def query_with_retry(
    host: str,
    port: int,
    payload: str,
    attempts: int = 2,
    backoff_s: float = 1.0,
    **kwargs,
) -> Tuple[str, int, int, Optional[str]]:
    """Envolve `query` com retry e backoff.

    Retorna (texto, bytes_lidos, tentativas_usadas, ultimo_erro).
    Uma resposta vazia tambem conta como falha e provoca nova tentativa --
    o script original simplesmente desistia em silencio.
    """
    last_error: Optional[str] = None
    used = 0

    for attempt in range(1, max(1, attempts) + 1):
        used = attempt
        try:
            text, nbytes = query(host, port, payload, **kwargs)
            if nbytes > 0:
                return text, nbytes, used, None
            last_error = "resposta vazia"
        except DriverError as exc:
            last_error = str(exc)

        if attempt < attempts:
            time.sleep(backoff_s * attempt)

    return "", 0, used, last_error
