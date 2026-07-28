# Plataforma DAMM

Plataforma web para cadastrar, testar e agendar comandos TCP em rádios DAMM,
com exposição HTTP das métricas para Telegraf/Prometheus.

Generaliza o script `damm_umac_mcch.ps1`: as 15 cadeias `elseif` de parsing
viraram **linhas de configuração no banco**. Adicionar um comando novo passa a
ser um `POST` (ou dois cliques na UI), não uma edição de código.

**Zero dependências** — apenas a stdlib do Python 3.9+.

---

## Uso

```bash
python3 run.py --seed      # cria o schema + o comando UMACSTATISTIC
python3 run.py             # sobe API + coletor em http://127.0.0.1:8787
```

Sem equipamento à mão? Suba o rádio simulado:

```bash
python3 tools/fake_radio.py --port 11024
# cadastre um dispositivo apontando para 127.0.0.1:11024
```

### Variáveis de ambiente

| Variável | Default | Descrição |
|---|---|---|
| `DAMM_DB` | `damm_platform.db` | Caminho do SQLite |
| `DAMM_HOST` | `127.0.0.1` | Interface de bind |
| `DAMM_PORT` | `8787` | Porta HTTP |
| `DAMM_TOKEN` | — | Se definido, exige header `X-Auth-Token` |

---

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| GET | `/` | UI web |
| GET | `/health` | Liveness + contadores |
| GET/POST | `/api/devices` | Lista / cria dispositivo |
| PUT/DELETE | `/api/devices/{id}` | Atualiza / remove |
| GET/POST | `/api/commands` | Lista / cria comando + regras |
| PUT/DELETE | `/api/commands/{id}` | Atualiza / remove |
| POST | `/api/commands/{id}/preview` | **Testa regras contra texto colado, sem tocar no rádio** |
| POST | `/api/bind` · `/api/unbind` | Vincula device × command |
| POST | `/api/execute` | Executa ad-hoc |
| GET | `/api/samples` | Consulta amostras (`?latest=1`) |
| GET | `/api/executions` | Histórico de execuções |
| GET | `/metrics` | Exposição Prometheus |
| GET | `/influx` | Exposição Influx Line Protocol |

### Telegraf

Substitui o `inputs.exec` que rodava o PowerShell:

```toml
[[inputs.http]]
  urls = ["http://127.0.0.1:8787/influx"]
  data_format = "influx"
  interval = "60s"
  # se DAMM_TOKEN estiver definido:
  # [inputs.http.headers]
  #   X-Auth-Token = "seu-token"
```

---

## Modelo de dados

```
devices          host, porta, wake, timeout
commands         payload, measurement, série, intervalo, nº de envios
parse_rules      match_prefix -> field_name (+ tipo, sufixo a remover)
device_commands  quais comandos rodam em quais dispositivos
samples          série temporal coletada
executions       auto-telemetria: toda execução, inclusive as que falham
```

### Como uma regra funciona

```
Current Calc carried traffic Uplink  :  45.2%  22.1%  11.0%   0.0%
└──────────── match_prefix ────────┘     └──── colunas posicionais ────┘
                                          MCCH  SCCH1  SCCH2  SCCH3
```

`field_name=curr_carried_ul_pct`, `value_type=float`, `strip_suffix=%`
→ produz 4 pontos, um por canal, com a tag `channel`.

---

## Cadastrando um comando novo

Pelo `/api/commands`:

```bash
curl -X POST http://127.0.0.1:8787/api/commands \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "rf-status",
    "payload": "S99/RFSTATUS",
    "measurement": "damm_rf",
    "series_label": "channel",
    "series_values": ["MCCH","SCCH1","SCCH2","SCCH3"],
    "send_count": 2,
    "interval_s": 60,
    "rules": [
      {"match_prefix":"Current Forward Power","field_name":"fwd_power","value_type":"float"},
      {"match_prefix":"Current VSWR","field_name":"vswr","value_type":"float"}
    ]
  }'
```

Fluxo recomendado, sem risco para produção:

1. `POST /api/execute` com `payload` exploratório → captura o texto bruto
2. `POST /api/commands/{id}/preview` com esse texto → ajusta as regras até
   `fields_missing` ficar vazio
3. `POST /api/bind` → entra no agendamento

---

## O que muda em relação ao script original

| Aspecto | Script | Plataforma |
|---|---|---|
| Novo comando | Editar código, novo `elseif` | `POST` / UI |
| Dispositivos | 1 IP hardcoded | N, com agendamento por comando |
| Falha | Silenciosa (`return` sem saída) | Registrada em `executions` com status e erro |
| Retry | Nenhum | 2 tentativas com backoff |
| Ordem dos fields | Hashtable PowerShell (não determinística) | Ordenada |
| Tipos | Tudo `float` | `int`/`float` por regra |
| Timestamp | Ausente (hora do servidor) | Explícito em ns |
| Fim da leitura | `DataAvailable` + sleep fixo | Timeout de ociosidade do socket |
| Testar regra | Só contra o rádio real | `/preview` com texto colado |

O ganho estrutural: **1 comando = 1 registro**, não 1 bloco de código.

---

## Segurança

Decisões deliberadas, dado que a ferramenta fala com infraestrutura de rádio:

- Comandos são **payloads de protocolo do equipamento por TCP**. Nunca vão para
  um shell, nunca viram `subprocess`, não há `eval`.
- O destino é sempre um dispositivo **previamente cadastrado** (allowlist). Não
  existe caminho para host arbitrário, nem no modo ad-hoc.
- Payloads passam por sanitização: só ASCII imprimível + CR/LF/TAB, teto de 512
  caracteres. Bloqueia injeção de bytes de controle no parser serial do rádio.
- Bind em `127.0.0.1` por padrão. Ao expor na rede, defina `DAMM_TOKEN` — há
  aviso em log se subir sem token fora do loopback.
- Resposta limitada a 1 MiB por leitura.

**Ainda não implementado:** TLS e usuários múltiplos. Para exposição além da
rede de gerência, coloque atrás de um proxy reverso com TLS.

---

## Testes

```bash
python3 -m unittest discover -s tests -v
```

41 testes, sem dependências externas:

- **27 unitários** — parser, sanitização do driver, escaping dos exporters, banco
- **14 de integração** — sobem o rádio simulado e o servidor HTTP em threads e
  exercitam a API real por socket: execução TCP ponta a ponta, formato do
  line protocol, enforcement de token, rejeição de regras e payloads inválidos,
  e registro de falha em dispositivo inalcançável

---

## Estrutura

```
damm-platform/
├── dammplat/
│   ├── db.py           SQLite + repositório
│   ├── driver.py       cliente TCP (semântica do script original)
│   ├── parser.py       parser declarativo de colunas
│   ├── exporters.py    Influx line protocol + Prometheus
│   ├── collector.py    agendador
│   ├── api.py          servidor HTTP + rotas
│   ├── seed.py         porta as 15 regras do UMACSTATISTIC
│   └── web/index.html  UI (arquivo único, sem CDN)
├── tools/fake_radio.py rádio simulado
├── tests/
└── run.py
```
