"""Exporters HTTP: Influx Line Protocol e Prometheus.

O endpoint /influx e um substituto direto do `Write-Output` do script
PowerShell -- o Telegraf consome com [[inputs.http]] + data_format="influx".
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

_PROM_SAFE = re.compile(r"[^a-zA-Z0-9_]")


# --------------------------------------------------------------------------
# Influx Line Protocol
# --------------------------------------------------------------------------

def escape_tag(value: Any) -> str:
    """Escapa tag key/value conforme line protocol.

    Ordem importa: a barra invertida vem primeiro, senao as barras
    inseridas pelos escapes seguintes seriam re-escapadas.
    """
    s = str(value)
    s = s.replace("\\", "\\\\")
    s = s.replace(" ", "\\ ")
    s = s.replace(",", "\\,")
    s = s.replace("=", "\\=")
    return s


def escape_measurement(value: Any) -> str:
    s = str(value)
    s = s.replace("\\", "\\\\")
    s = s.replace(" ", "\\ ")
    s = s.replace(",", "\\,")
    return s


def format_field_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return "%di" % value
    if isinstance(value, float):
        # repr evita notacao cientifica indesejada em magnitudes normais
        return repr(value)
    s = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return '"%s"' % s


def to_line_protocol(samples: List[Dict[str, Any]]) -> str:
    """Converte as amostras mais recentes em linhas Influx."""
    lines: List[str] = []

    for sample in samples:
        fields = sample.get("fields") or {}
        if not fields:
            continue

        tags: Dict[str, str] = {
            "device": escape_tag(sample.get("device_name") or ""),
            "host_ip": escape_tag(sample.get("host") or ""),
            "port": escape_tag(sample.get("port") or ""),
        }
        if sample.get("site"):
            tags["site"] = escape_tag(sample["site"])

        label = sample.get("series_label")
        series_value = sample.get("series_value")
        if label and series_value and series_value != "_":
            tags[escape_tag(label)] = escape_tag(series_value)

        tag_str = ",".join("%s=%s" % (k, v) for k, v in sorted(tags.items()) if v != "")

        # Ordem deterministica dos fields -- o script original iterava um
        # hashtable do PowerShell, cuja ordem nao e garantida.
        field_str = ",".join(
            "%s=%s" % (k, format_field_value(v))
            for k, v in sorted(fields.items())
        )

        measurement = escape_measurement(sample.get("measurement") or "damm")
        prefix = "%s,%s" % (measurement, tag_str) if tag_str else measurement
        lines.append("%s %s %d" % (prefix, field_str, int(sample["ts_ns"])))

    return "\n".join(lines) + ("\n" if lines else "")


# --------------------------------------------------------------------------
# Prometheus
# --------------------------------------------------------------------------

def _prom_name(value: str) -> str:
    name = _PROM_SAFE.sub("_", str(value))
    if name and name[0].isdigit():
        name = "_" + name
    return name


def _prom_label(value: Any) -> str:
    s = str(value)
    s = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return s


def to_prometheus(samples: List[Dict[str, Any]],
                  stats: List[Dict[str, Any]]) -> str:
    """Formato texto do Prometheus (metricas + auto-telemetria)."""
    # Agrupa por nome de metrica para emitir um unico HELP/TYPE por serie.
    metrics: Dict[str, List[str]] = {}

    for sample in samples:
        fields = sample.get("fields") or {}
        measurement = _prom_name(sample.get("measurement") or "damm")

        labels = [
            'device="%s"' % _prom_label(sample.get("device_name") or ""),
            'host_ip="%s"' % _prom_label(sample.get("host") or ""),
        ]
        if sample.get("site"):
            labels.append('site="%s"' % _prom_label(sample["site"]))

        label = sample.get("series_label")
        series_value = sample.get("series_value")
        if label and series_value and series_value != "_":
            labels.append('%s="%s"' % (_prom_name(label),
                                       _prom_label(series_value)))

        label_str = "{%s}" % ",".join(labels)

        for key, value in sorted(fields.items()):
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                continue
            name = "%s_%s" % (measurement, _prom_name(key))
            metrics.setdefault(name, []).append("%s%s %s" % (name, label_str, value))

    out: List[str] = []
    for name in sorted(metrics):
        out.append("# HELP %s Coletado via plataforma DAMM." % name)
        out.append("# TYPE %s gauge" % name)
        out.extend(metrics[name])

    # --- auto-telemetria: saude da propria coleta ---
    if stats:
        out.append("# HELP damm_platform_executions_total Execucoes por status.")
        out.append("# TYPE damm_platform_executions_total counter")
        for row in stats:
            out.append(
                'damm_platform_executions_total{device="%s",command="%s",status="%s"} %d'
                % (_prom_label(row.get("device_name") or ""),
                   _prom_label(row.get("command_name") or ""),
                   _prom_label(row.get("status") or ""),
                   int(row.get("n") or 0)))

        out.append("# HELP damm_platform_last_execution_timestamp_seconds "
                   "Ultima execucao (epoch).")
        out.append("# TYPE damm_platform_last_execution_timestamp_seconds gauge")
        seen = set()
        for row in stats:
            key = (row.get("device_name"), row.get("command_name"))
            if key in seen:
                continue
            seen.add(key)
            out.append(
                'damm_platform_last_execution_timestamp_seconds'
                '{device="%s",command="%s"} %s'
                % (_prom_label(row.get("device_name") or ""),
                   _prom_label(row.get("command_name") or ""),
                   row.get("last_at") or 0))

    return "\n".join(out) + ("\n" if out else "")
