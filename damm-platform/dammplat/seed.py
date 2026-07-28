"""Seed inicial: porta o script damm_umac_mcch.ps1 para dados.

As 15 cadeias `elseif` do script original viram 15 linhas em `parse_rules`.
Adicionar um comando novo passa a ser um POST, nao uma edicao de codigo.
"""

from __future__ import annotations

from typing import Optional

from . import db

# Contadores de frame/oportunidade -> inteiros.
# Percentuais -> float, com '%' removido.
#
# Tipar explicitamente evita um problema real do InfluxDB: o tipo de um field
# e fixado na primeira escrita. Se o mesmo field oscilar entre int e float,
# as escritas seguintes sao rejeitadas por conflito de tipo.
UMAC_RULES = [
    {"match_prefix": "Current UL Opportunity Linearization",
     "field_name": "ul_opp_linearization",   "value_type": "int"},
    {"match_prefix": "Current UL Opportunity ReservdAccess",
     "field_name": "ul_opp_reserved_access", "value_type": "int"},
    {"match_prefix": "Current UL Opportunity RandomAccess",
     "field_name": "ul_opp_random_access",   "value_type": "int"},
    {"match_prefix": "Current UL Decoded ReservedAccess",
     "field_name": "ul_decoded_reserved",    "value_type": "int"},
    {"match_prefix": "Current UL Decoded RandomAccess",
     "field_name": "ul_decoded_random",      "value_type": "int"},
    {"match_prefix": "Current UL Undecodable RA above TH",
     "field_name": "ul_undec_above_th",      "value_type": "int"},
    {"match_prefix": "Current UL Undecodable RA below TH",
     "field_name": "ul_undec_below_th",      "value_type": "int"},
    {"match_prefix": "Current DL BSCH",
     "field_name": "dl_bsch",                "value_type": "int"},
    {"match_prefix": "Current DL BNCH",
     "field_name": "dl_bnch",                "value_type": "int"},
    {"match_prefix": "Current DL Signalling",
     "field_name": "dl_signalling",          "value_type": "int"},
    {"match_prefix": "Current DL Free",
     "field_name": "dl_free",                "value_type": "int"},
    {"match_prefix": "Current Calc offered traffic RA",
     "field_name": "curr_offered_ra_pct",    "value_type": "float",
     "strip_suffix": "%"},
    {"match_prefix": "Current Calc carried traffic RA",
     "field_name": "curr_carried_ra_pct",    "value_type": "float",
     "strip_suffix": "%"},
    {"match_prefix": "Current Calc carried traffic Uplink",
     "field_name": "curr_carried_ul_pct",    "value_type": "float",
     "strip_suffix": "%"},
    {"match_prefix": "Current Calc carried traffic Downlnk",
     "field_name": "curr_carried_dl_pct",    "value_type": "float",
     "strip_suffix": "%"},
]


def seed(db_path: Optional[str] = None, host: str = "172.16.1.10",
         port: int = 1024) -> dict:
    """Cria o dispositivo e o comando UMACSTATISTIC. Idempotente por nome."""
    db.init_db(db_path)

    existing_devices = {d["name"]: d for d in db.list_devices(path=db_path)}
    if "radio-01" in existing_devices:
        device_id = int(existing_devices["radio-01"]["id"])
    else:
        device_id = db.create_device(
            name="radio-01",
            host=host,
            port=port,
            site="GALEAO",
            wake_sequence="!",
            timeout_s=5.0,
            path=db_path,
        )

    existing_commands = {c["name"]: c for c in db.list_commands(path=db_path)}
    if "umac-statistic" in existing_commands:
        command_id = int(existing_commands["umac-statistic"]["id"])
    else:
        command_id = db.create_command(
            name="umac-statistic",
            payload="S99/UMACSTATISTIC",
            measurement="damm_umac_current",
            rules=UMAC_RULES,
            send_count=2,        # o radio ignora o primeiro envio
            send_delay_ms=400,
            wake_delay_ms=1000,
            series_label="channel",
            series_values=["MCCH", "SCCH1", "SCCH2", "SCCH3"],
            interval_s=60,
            path=db_path,
        )

    db.bind(device_id, command_id, path=db_path)

    return {"device_id": device_id, "command_id": command_id,
            "rules": len(UMAC_RULES)}


# Amostra sintetica no formato do radio -- usada nos testes e no botao
# "carregar exemplo" da UI.
SAMPLE_OUTPUT = """
UMAC STATISTIC
                                        MCCH   SCCH1  SCCH2  SCCH3
Current UL Opportunity Linearization :    120     60     30      0
Current UL Opportunity ReservdAccess :    450    220    110      0
Current UL Opportunity RandomAccess  :    300    150     75      0
Current UL Decoded ReservedAccess    :    430    210    105      0
Current UL Decoded RandomAccess      :    280    140     70      0
Current UL Undecodable RA above TH   :     12      6      3      0
Current UL Undecodable RA below TH   :      8      4      2      0
Current DL BSCH                      :    100     50     25      0
Current DL BNCH                      :     90     45     22      0
Current DL Signalling                :    600    300    150      0
Current DL Free                      :   1200    600    300      0
Current Calc offered traffic RA      :  12.5%   6.1%   3.0%   0.0%
Current Calc carried traffic RA      :  11.8%   5.9%   2.9%   0.0%
Current Calc carried traffic Uplink  :  45.2%  22.1%  11.0%   0.0%
Current Calc carried traffic Downlnk :  38.7%  19.3%   9.6%   0.0%
END
""".strip()
