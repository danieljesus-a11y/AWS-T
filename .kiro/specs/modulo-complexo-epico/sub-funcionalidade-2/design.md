# Design - Sub-funcionalidade 2

> **Contexto:** Contratos de API locais e decisoes tecnicas desta sub-funcionalidade.
> Deve respeitar a arquitetura macro definida em `../epic-design.md`.

---

## 1. Arquitetura Local

### 1.1 Diagrama de Componentes

```
┌────────────────────────────────┐
│       Sub-funcionalidade 2      │
│                                 │
│  ┌──────────┐   ┌──────────┐  │
│  │ Consumer │──>│ Service   │  │
│  └──────────┘   └──────────┘  │
│  ┌──────────┐        │         │
│  │ Handler  │──>     │         │
│  └──────────┘        v         │
│              ┌──────────────┐  │
│              │  Repository  │  │
│              └──────────────┘  │
└────────────────────────────────┘
         │              │
         v              v
   [Event Bus]    [Database]
```

---

## 2. Contratos de API Locais

### 2.1 Endpoints

#### `GET /api/v1/[recurso-2]`

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "campo": "valor"
    }
  ],
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 100
  }
}
```

---

## 3. Eventos Consumidos

| Evento | Origem | Acao |
|--------|--------|------|
| `[recurso].created` | Sub-func 1 | [Processar/Reagir] |

---

## 4. Eventos Publicados

| Evento | Trigger | Payload |
|--------|---------|---------|
| `[recurso-2].processed` | Apos processamento | `{ id, result, timestamp }` |

---

## 5. Tratamento de Erros

| Cenario | Codigo | Acao |
|---------|--------|------|
| Evento invalido | - | Dead Letter Queue + alerta |
| Timeout externo | 504 | Retry com backoff |
| Erro interno | 500 | Log + alerta |
