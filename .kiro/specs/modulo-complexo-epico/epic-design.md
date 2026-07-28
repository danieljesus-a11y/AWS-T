# Epic Design - Modulo Complexo

> **Padrao:** Epicos com estimativa acima de 80h.
> Este documento define a Arquitetura Macro do modulo (ex: banco compartilhado, event bus, etc.)

---

## 1. Visao Arquitetural Macro

### 1.1 Diagrama de Contexto (C4 - Nivel 1)

```
┌─────────────────────────────────────────────────┐
│                   SISTEMA                        │
│                                                  │
│  ┌──────────────┐    ┌──────────────┐          │
│  │ Sub-func 1   │───>│ Sub-func 2   │          │
│  └──────────────┘    └──────────────┘          │
│         │                    │                   │
│         v                    v                   │
│  ┌──────────────────────────────────┐          │
│  │     Camada Compartilhada         │          │
│  │  (Banco, Cache, Event Bus)       │          │
│  └──────────────────────────────────┘          │
└─────────────────────────────────────────────────┘
         │                    │
         v                    v
   [Sistemas Externos]  [Servicos de Infra]
```

### 1.2 Principios Arquiteturais

- **Desacoplamento:** Sub-funcionalidades comunicam via contratos, nao implementacoes.
- **Consistencia Eventual:** Eventos assincronos para operacoes cross-module.
- **Fail-safe:** Cada sub-funcionalidade pode operar isolada em modo degradado.

---

## 2. Infraestrutura Compartilhada

### 2.1 Banco de Dados

| Recurso | Tipo | Justificativa | Compartilhado por |
|---------|------|---------------|-------------------|
| [DB Principal] | PostgreSQL/DynamoDB | [Motivo] | Todas sub-funcs |
| [Cache] | Redis/ElastiCache | [Motivo] | Sub-func 1, 2 |
| [Busca] | OpenSearch | [Motivo] | Sub-func N |

### 2.2 Mensageria / Eventos

| Topico/Fila | Produtor | Consumidor | Formato |
|------------|----------|-----------|---------|
| [evento.criado] | Sub-func 1 | Sub-func 2 | CloudEvents |
| [evento.atualizado] | Sub-func 2 | Sub-func N | CloudEvents |

### 2.3 Servicos Compartilhados

| Servico | Responsabilidade | Interface |
|---------|-----------------|-----------|
| Auth Service | Autenticacao/Autorizacao | OAuth2 + JWT |
| Notification Service | Envio de notificacoes | REST + SQS |
| Audit Service | Registro de auditoria | Event-driven |

---

## 3. Contratos entre Sub-funcionalidades

### 3.1 Sub-func 1 -> Sub-func 2

**Tipo:** Sincrono (REST) / Assincrono (Evento)

```json
{
  "event_type": "[tipo.do.evento]",
  "version": "1.0",
  "data": {
    "campo": "tipo - descricao"
  }
}
```

### 3.2 Sub-func 2 -> Sub-func N

**Tipo:** [Sincrono/Assincrono]

```json
{
  "campo": "tipo - descricao"
}
```

---

## 4. Decisoes Arquiteturais (ADRs)

### ADR-001: [Escolha de Banco de Dados]
- **Status:** Aceita
- **Contexto:** [Necessidade]
- **Opcoes Avaliadas:** [Opcao A, Opcao B, Opcao C]
- **Decisao:** [Opcao escolhida]
- **Consequencias:** [Positivas e negativas]

### ADR-002: [Estrategia de Comunicacao]
- **Status:** Aceita
- **Contexto:** [Necessidade]
- **Opcoes Avaliadas:** [REST, gRPC, Eventos]
- **Decisao:** [Opcao escolhida]
- **Consequencias:** [Positivas e negativas]

---

## 5. Seguranca Global

### 5.1 Modelo de Autorizacao
- [RBAC / ABAC / Policy-based]
- Permissoes por sub-funcionalidade

### 5.2 Criptografia
- Em repouso: [AES-256 / KMS]
- Em transito: [TLS 1.3]
- Campos sensiveis: [Estrategia]

### 5.3 Auditoria
- Todos os acessos a dados sensiveis sao logados.
- Retencao: [X] meses.
- Formato: [Estruturado / JSON]

---

## 6. Estrategia de Deploy

### 6.1 Topologia

```
[Diagrama de deploy - ex: multi-AZ, multi-region]
```

### 6.2 Estrategia de Release
- [ ] Blue/Green
- [ ] Canary
- [ ] Feature Flags
- [ ] Rolling Update

### 6.3 Rollback
- [Estrategia de rollback automatico]
- [Criterios para trigger de rollback]

---

## 7. Observabilidade

### 7.1 Metricas de Negocio (Golden Signals)
| Metrica | Descricao | Alerta |
|---------|-----------|--------|
| Latencia | p50, p95, p99 | > [X]ms |
| Trafego | Requests/s | > [X] rps |
| Erros | Taxa de erro | > [X]% |
| Saturacao | CPU/Mem/Disco | > [X]% |

### 7.2 Tracing Distribuido
- [OpenTelemetry / X-Ray / Jaeger]
- Trace context propagado entre sub-funcionalidades

### 7.3 Dashboards
- Dashboard operacional por sub-funcionalidade
- Dashboard de negocio consolidado

---

## 8. Plano de Capacidade

| Recurso | Atual | Projetado (6m) | Projetado (12m) |
|---------|-------|---------------|-----------------|
| Requests/s | [X] | [X] | [X] |
| Storage | [X] GB | [X] GB | [X] GB |
| Usuarios | [X] | [X] | [X] |
