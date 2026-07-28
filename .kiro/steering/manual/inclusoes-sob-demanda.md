# Inclusoes Sob Demanda

> **Tipo:** Manual (ativado explicitamente pelo desenvolvedor)
> Estes documentos so sao injetados quando o desenvolvedor solicita explicitamente.
> Use para contextos especializados que nao se aplicam a toda interacao.

---

## Como Ativar

O desenvolvedor ativa manualmente referenciando o documento:
- Via comando: `/include <nome-do-documento>`
- Via referencia: `#[[file:.kiro/steering/manual/<arquivo>.md]]`

---

## Documentos Disponiveis

### 1. Guia de Migracao de Banco de Dados

**Quando usar:** Ao criar ou modificar migrations.

**Conteudo:**
- Migrations devem ser reversiveis (up/down).
- Nunca alterar migrations ja executadas em producao.
- Testar migration em dump de producao antes de aplicar.
- Migrations pesadas (ALTER TABLE em tabelas grandes) devem ser feitas em horario de baixo trafego.
- Usar transacoes onde o banco suportar.
- Nomenclatura: `YYYYMMDDHHMMSS_descricao_da_mudanca`

---

### 2. Guia de Deploy em Producao

**Quando usar:** Ao preparar um release para producao.

**Checklist pre-deploy:**
- [ ] Todos os testes passando em CI
- [ ] Code review aprovado
- [ ] Changelogs atualizados
- [ ] Feature flags configuradas
- [ ] Rollback plan documentado
- [ ] Comunicacao com stakeholders feita
- [ ] Monitoramento/alertas verificados
- [ ] Migrations testadas em staging

**Estrategia de rollback:**
1. Detectar problema (alertas ou observacao manual)
2. Decidir rollback vs hotfix (SLA: 5 min para decisao)
3. Executar rollback automatizado
4. Comunicar stakeholders
5. Post-mortem em ate 48h

---

### 3. Guia de Onboarding de Novo Membro

**Quando usar:** Ao configurar ambiente para novo desenvolvedor.

**Steps:**
1. Clonar repositorio e instalar dependencias
2. Configurar variaveis de ambiente (copiar `.env.example`)
3. Executar migrations locais
4. Rodar suite de testes (deve passar 100%)
5. Revisar `constitution.md` e steering files
6. Primeiro PR: task de warmup (bug fix simples ou melhoria de docs)

---

### 4. Guia de Troubleshooting

**Quando usar:** Ao debugar problemas em producao.

**Fluxo de investigacao:**
1. **Verificar alertas** - Dashboards e alertas ativos
2. **Logs recentes** - Filtrar por timestamp e service
3. **Metricas** - Latencia, error rate, throughput
4. **Traces** - Rastrear request especifico
5. **Dependencias** - Status de servicos externos
6. **Rollback** - Se necessario, reverter ultimo deploy

**Ferramentas:**
- Logs: [CloudWatch / ELK / Datadog]
- Metricas: [CloudWatch / Prometheus + Grafana]
- Traces: [X-Ray / Jaeger / OpenTelemetry]
- Alertas: [PagerDuty / OpsGenie / SNS]

---

### 5. Guia de Performance e Otimizacao

**Quando usar:** Ao otimizar performance de um servico.

**Metodologia:**
1. **Medir** antes de otimizar (baseline)
2. **Identificar** bottleneck (profiling)
3. **Hipotese** sobre causa raiz
4. **Implementar** otimizacao
5. **Validar** com benchmark comparativo
6. **Monitorar** em producao

**Checklist de performance:**
- [ ] Queries otimizadas (EXPLAIN ANALYZE)
- [ ] Indices adequados
- [ ] Cache implementado onde aplicavel
- [ ] Connection pooling configurado
- [ ] Paginacao em listagens
- [ ] Compressao de response (gzip)
- [ ] CDN para assets estaticos
- [ ] Lazy loading onde aplicavel

---

> **Para adicionar novos guias:** Crie um novo arquivo .md neste diretorio
> e documente quando e como deve ser usado.
