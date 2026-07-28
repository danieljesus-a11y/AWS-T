"""Parser declarativo de saida textual de radio.

Porte de `Extract-Columns` + a cadeia de 15 `elseif` do script PowerShell
original, mas com as regras vindo do banco em vez de hardcoded.

Formato esperado da saida do radio:

    Current UL Opportunity Linearization :   123   45   67   89
    Current Calc carried traffic RA      :  12.5%  3.1%  0.0%  0.0%
                                        ^        ^
                                    separador  colunas posicionais
                                               (MCCH, SCCH1, SCCH2, SCCH3)
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

# Quebra em linhas por CR, LF ou CRLF (equivale ao -split "(`r`n|`n|`r)")
_LINE_SPLIT = re.compile(r"\r\n|\r|\n")
_WS_SPLIT = re.compile(r"\s+")

VALUE_TYPES = ("float", "int")


def split_lines(text: str) -> List[str]:
    return [ln.strip() for ln in _LINE_SPLIT.split(text or "") if ln.strip()]


def extract_columns(line: str, strip_suffix: Optional[str] = None,
                    value_type: str = "float") -> List[Optional[float]]:
    """Extrai os valores numericos a direita do primeiro ':'.

    Retorna None nas posicoes que nao converteram, preservando o
    alinhamento posicional das colunas.
    """
    if ":" not in line:
        return []

    part = line.split(":", 1)[1].strip()
    if not part:
        return []

    values: List[Optional[float]] = []
    for raw in _WS_SPLIT.split(part):
        if not raw:
            values.append(None)
            continue

        token = raw
        if strip_suffix:
            token = token.rstrip(strip_suffix)
        token = token.strip()

        if not token or token.upper() in ("N/A", "-", "--"):
            values.append(None)
            continue

        # Normaliza separador decimal (vírgula -> ponto)
        token = token.replace(",", ".")

        try:
            number = float(token)
        except (TypeError, ValueError):
            values.append(None)
            continue

        if value_type == "int":
            try:
                values.append(int(round(number)))
            except (TypeError, ValueError, OverflowError):
                values.append(None)
        else:
            values.append(number)

    return values


def parse(text: str, rules: List[Dict[str, Any]],
          series_values: Optional[List[str]] = None) -> Dict[str, Dict[str, Any]]:
    """Aplica as regras e devolve {series_value: {field_name: valor}}.

    Se `series_values` estiver vazio, usa a chave unica "_" (comando de
    valor escalar, sem colunas por canal).
    """
    labels = list(series_values or []) or ["_"]

    result: Dict[str, Dict[str, Any]] = {}
    for label in labels:
        result[label] = {}

    if not text or not rules:
        return result

    # Ordena por prefixo mais longo primeiro: evita que "Current DL BSCH"
    # seja capturado por uma regra mais curta como "Current DL B".
    ordered = sorted(rules, key=lambda r: len(r["match_prefix"]), reverse=True)

    for line in split_lines(text):
        for rule in ordered:
            prefix = rule["match_prefix"]
            if not line.startswith(prefix):
                continue

            values = extract_columns(
                line,
                strip_suffix=rule.get("strip_suffix"),
                value_type=rule.get("value_type", "float"),
            )
            if not values:
                break

            for i, label in enumerate(labels):
                if i >= len(values):
                    break
                if values[i] is not None:
                    result[label][rule["field_name"]] = values[i]

            break  # uma linha satisfaz no maximo uma regra

    return result


def validate_rules(rules: List[Dict[str, Any]]) -> List[str]:
    """Valida regras antes de gravar. Retorna lista de erros."""
    errors: List[str] = []
    seen = set()

    for i, rule in enumerate(rules):
        where = "regra[%d]" % i

        prefix = (rule.get("match_prefix") or "").strip()
        if not prefix:
            errors.append("%s: match_prefix vazio" % where)

        field = (rule.get("field_name") or "").strip()
        if not field:
            errors.append("%s: field_name vazio" % where)
        elif not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", field):
            errors.append(
                "%s: field_name '%s' invalido (use [a-z0-9_], "
                "comecando por letra)" % (where, field))

        vtype = rule.get("value_type", "float")
        if vtype not in VALUE_TYPES:
            errors.append("%s: value_type '%s' invalido (use %s)"
                          % (where, vtype, " ou ".join(VALUE_TYPES)))

        if field:
            if field in seen:
                errors.append("%s: field_name '%s' duplicado" % (where, field))
            seen.add(field)

    return errors
