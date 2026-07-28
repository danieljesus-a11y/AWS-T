# Epic Requirements - Modulo Complexo

> **Padrao:** Epicos com estimativa acima de 80h.
> Este documento define as Regras Globais do modulo, incluindo leis, compliance e requisitos transversais.

---

## 1. Visao Geral do Epico

**Nome do Modulo:** [Nome do modulo/epico]
**Owner:** [Tech Lead responsavel]
**Data de Criacao:** [YYYY-MM-DD]
**Estimativa Total:** [X]h (acima de 80h)
**Status:** [ ] Planejamento | [ ] Em Andamento | [ ] Concluido

---

## 2. Objetivo Estrategico

> Qual problema de negocio este epico resolve? Como se conecta com a estrategia?

[Descricao do objetivo estrategico]

---

## 3. Requisitos Globais do Modulo

### 3.1 Requisitos de Negocio

| ID | Requisito | Prioridade | Sub-funcionalidade |
|----|-----------|------------|-------------------|
| RN-001 | [Descricao] | Must Have | [sub-func-1] |
| RN-002 | [Descricao] | Must Have | [sub-func-2] |
| RN-003 | [Descricao] | Should Have | [sub-func-1, sub-func-2] |
| RN-004 | [Descricao] | Could Have | [sub-func-2] |

### 3.2 Requisitos de Compliance / Regulatorio

| ID | Regulamento | Requisito | Impacto |
|----|------------|-----------|---------|
| RC-001 | LGPD | [Descricao] | [Sub-funcionalidades afetadas] |
| RC-002 | SOX | [Descricao] | [Sub-funcionalidades afetadas] |
| RC-003 | PCI-DSS | [Descricao] | [Sub-funcionalidades afetadas] |

### 3.3 Requisitos Nao-Funcionais Globais

| ID | Categoria | Requisito | Metrica |
|----|-----------|-----------|---------|
| RNF-001 | Performance | [Descricao] | < [X]ms p99 |
| RNF-002 | Escalabilidade | [Descricao] | [X] req/s |
| RNF-003 | Disponibilidade | [Descricao] | [X]% uptime |
| RNF-004 | Seguranca | [Descricao] | [Padrao] |

---

## 4. Sub-funcionalidades

| # | Nome | Estimativa | Dependencias | Status |
|---|------|-----------|--------------|--------|
| 1 | [sub-funcionalidade-1] | [X]h | - | [ ] Pendente |
| 2 | [sub-funcionalidade-2] | [X]h | sub-func-1 | [ ] Pendente |
| 3 | [sub-funcionalidade-N] | [X]h | sub-func-1 | [ ] Pendente |

---

## 5. Restricoes e Premissas Globais

### Restricoes
- [Restricao de infraestrutura]
- [Restricao de budget/timeline]
- [Restricao regulatoria]

### Premissas
- [Premissa de disponibilidade de time]
- [Premissa de integracao com sistemas legados]

---

## 6. Riscos

| ID | Risco | Probabilidade | Impacto | Mitigacao |
|----|-------|--------------|---------|-----------|
| R-001 | [Descricao] | Alta/Media/Baixa | Alto/Medio/Baixo | [Estrategia] |
| R-002 | [Descricao] | Alta/Media/Baixa | Alto/Medio/Baixo | [Estrategia] |

---

## 7. Stakeholders

| Nome | Papel | Interesse | Comunicacao |
|------|-------|-----------|-------------|
| [Nome] | Product Owner | Funcionalidades | Semanal |
| [Nome] | Tech Lead | Arquitetura | Diario |
| [Nome] | Compliance | Regulatorio | Quinzenal |

---

## 8. Cronograma Macro

| Fase | Inicio | Fim | Entregavel |
|------|--------|-----|-----------|
| Planejamento | [Data] | [Data] | Epic requirements + design |
| Sub-func 1 | [Data] | [Data] | [Entregavel] |
| Sub-func 2 | [Data] | [Data] | [Entregavel] |
| Integracao | [Data] | [Data] | Modulo completo |
| Estabilizacao | [Data] | [Data] | Release ready |

---

## 9. Historico de Revisoes

| Data | Autor | Descricao da Mudanca |
|------|-------|---------------------|
| [YYYY-MM-DD] | [Nome] | Criacao inicial |
