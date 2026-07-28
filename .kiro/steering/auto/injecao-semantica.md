# Injecao Semantica por Similaridade Vetorial

> **Tipo:** Auto (injecao automatica por similaridade)
> Estes documentos sao injetados automaticamente quando o contexto da conversa
> tem alta similaridade semantica com o conteudo aqui definido.

---

## Quando Este Documento e Ativado

Este steering e injetado automaticamente quando o agente detecta que a conversa
envolve topicos relacionados aos dominos definidos abaixo. Nao requer ativacao
manual pelo desenvolvedor.

---

## Dominios de Conhecimento

### API Design
- Seguir REST maturity level 2+ (verbos HTTP, status codes corretos).
- Versionamento via path: `/api/v1/`, `/api/v2/`.
- Paginacao: cursor-based para alta performance, offset para simplicidade.
- Rate limiting: obrigatorio em endpoints publicos.
- HATEOAS: opcional, recomendado para APIs publicas.

### Database
- Migrations devem ser idempontentes e reversiveis.
- Indices: criar para campos usados em WHERE e JOIN.
- Soft delete preferido sobre hard delete para dados de negocio.
- Connection pooling obrigatorio.
- Read replicas para queries pesadas.

### Autenticacao e Autorizacao
- OAuth2 + OIDC para autenticacao.
- JWT com expiracao curta (15min access, 7d refresh).
- RBAC para autorizacao de recursos.
- Principio do menor privilegio.
- Rotacao de secrets automatizada.

### Mensageria e Eventos
- Eventos devem ser idempontentes (consumers preparados para replay).
- Dead Letter Queue para mensagens que falharam N vezes.
- Schema registry para controle de versao de eventos.
- Formato: CloudEvents spec.
- Retry com exponential backoff.

### Infraestrutura AWS
- IaC obrigatorio (Terraform, CDK ou CloudFormation).
- Multi-AZ para alta disponibilidade.
- Tags obrigatorias: `project`, `environment`, `owner`, `cost-center`.
- Least privilege IAM policies.
- VPC com subnets publicas e privadas separadas.

### Testes
- Piramide de testes: muitos unitarios, poucos E2E.
- Mocks para dependencias externas em unitarios.
- Containers (testcontainers) para testes de integracao.
- Fixtures reutilizaveis e deterministicas.
- CI deve rodar testes em cada PR.

---

## Exemplo de Ativacao

Se o desenvolvedor perguntar:
- "Como criar um endpoint?" → Injeta secao API Design
- "Preciso configurar o banco" → Injeta secao Database
- "Como autenticar usuarios?" → Injeta secao Autenticacao
- "Quero publicar um evento" → Injeta secao Mensageria

---

> **Nota:** O conteudo e injetado parcialmente, apenas as secoes relevantes ao contexto.
