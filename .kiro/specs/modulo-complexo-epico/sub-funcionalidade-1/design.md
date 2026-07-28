# Design - Sub-funcionalidade 1

> **Contexto:** Contratos de API locais e decisoes tecnicas desta sub-funcionalidade.
> Deve respeitar a arquitetura macro definida em `../epic-design.md`.

---

## 1. Arquitetura Local

### 1.1 Diagrama de Componentes

```
┌────────────────────────────────┐
│       Sub-funcionalidade 1      │
│                                 │
│  ┌─────────┐   ┌─────────┐    │
│  │ Handler │──>│ Service  │    │
│  └─────────┘   └─────────┘    │
│                      │          │
│              ┌───────┴───────┐ │
│              │  Repository   │ │
│              └───────────────┘ │
└────────────────────────────────┘
         │              │
         v              v
   [Event Bus]    [Database]
```

### 1.2 Camadas

| Camada | Responsabilidade | Padrao |
|--------|-----------------|--------|
| Handler/Controller | Receber requests, validar input | Adapter |
| Service | Logica de negocio | Domain Service |
| Repository | Acesso a dados | Repository Pattern |
| Events | Publicacao de eventos | Publisher |

---

## 2. Contratos de API Locais

### 2.1 Endpoints

#### `POST /api/v1/[recurso]`

**Descricao:** [Criar recurso]

**Headers:**
```
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "campo_obrigatorio": "string",
  "campo_opcional": "string | null"
}
```

**Response (201):**
```json
{
  "id": "uuid",
  "campo_obrigatorio": "string",
  "created_at": "ISO-8601"
}
```

#### `GET /api/v1/[recurso]/:id`

**Response (200):**
```json
{
  "id": "uuid",
  "campo": "valor",
  "status": "active"
}
```

---

## 3. Modelo de Dados Local

### 3.1 Tabelas/Colecoes

```sql
CREATE TABLE [recurso] (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  campo_1 VARCHAR(255) NOT NULL,
  campo_2 INTEGER,
  status VARCHAR(50) DEFAULT 'active',
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_[recurso]_status ON [recurso](status);
```

---

## 4. Eventos Publicados

| Evento | Trigger | Payload |
|--------|---------|---------|
| `[recurso].created` | Apos criacao | `{ id, campo_1, timestamp }` |
| `[recurso].updated` | Apos atualizacao | `{ id, changes, timestamp }` |

---

## 5. Tratamento de Erros

| Cenario | Codigo | Acao |
|---------|--------|------|
| Input invalido | 400 | Retorna detalhes de validacao |
| Nao encontrado | 404 | Log + retorno padrao |
| Conflito | 409 | Retorna estado atual |
| Erro interno | 500 | Log + alerta + retry |

---

## 6. Decisoes Tecnicas Locais

### DT-001: [Titulo]
- **Decisao:** [O que foi decidido]
- **Motivo:** [Por que]
- **Alternativas:** [O que foi descartado]
