# Diretrizes Globais - Injetadas em Toda Chamada

> **Tipo:** Always (sempre ativo)
> Estas diretrizes sao injetadas automaticamente em TODA interacao com o agente.
> Use para regras inegociaveis e padroes universais do projeto.

---

## 1. Idioma e Comunicacao

- Codigo: **ingles** (variaveis, funcoes, classes, commits).
- Comentarios: ingles ou portugues conforme preferencia do time.
- Documentacao tecnica: ingles.
- Comunicacao com stakeholders: portugues.

---

## 2. Padroes de Codigo Obrigatorios

### 2.1 Seguranca
- NUNCA commitar secrets, tokens ou senhas no repositorio.
- Usar variaveis de ambiente ou secrets manager para credenciais.
- Validar TODOS os inputs de usuario (never trust user input).
- Sanitizar outputs para prevenir XSS.

### 2.2 Qualidade
- Todo codigo novo DEVE ter testes (cobertura minima: 80%).
- Funcoes devem ter no maximo 30 linhas.
- Complexidade ciclomatica maxima: 10.
- DRY: extrair logica duplicada em funcoes/modulos reutilizaveis.

### 2.3 Nomenclatura
- Variaveis/funcoes: `camelCase`
- Classes/Tipos: `PascalCase`
- Constantes: `UPPER_SNAKE_CASE`
- Arquivos: `kebab-case`
- Branches: `tipo/descricao-curta`

---

## 3. Git e Versionamento

### 3.1 Commits
```
<tipo>(<escopo>): <descricao imperativa, max 72 chars>
```
Tipos: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `ci`

### 3.2 Branches
- `main` → producao (protegida, somente via PR)
- `develop` → integracao
- `feature/<nome>` → funcionalidades
- `fix/<nome>` → correcoes
- `hotfix/<nome>` → emergencias em producao

### 3.3 Pull Requests
- Titulo claro e descritivo (max 70 chars).
- Descricao com: o que, por que, como testar.
- Minimo 1 aprovacao para merge.
- Squash merge para manter historico limpo.

---

## 4. Arquitetura

- Seguir principios SOLID.
- Preferir composicao sobre heranca.
- Camadas claras: Handler → Service → Repository.
- Injecao de dependencia obrigatoria.
- Interfaces para servicos externos (facilitar mocks).

---

## 5. Error Handling

- NUNCA engolir exceptions silenciosamente.
- Logar com contexto suficiente para debug.
- Usar tipos de erro custom para dominio.
- Retornar mensagens amigaveis para usuario final.
- Manter stack trace nos logs internos.

---

## 6. Performance

- Queries N+1 sao proibidas.
- Paginacao obrigatoria em listagens.
- Cache onde aplicavel (invalidacao explicita).
- Timeouts configurados para todas chamadas externas.

---

> **Nota:** Violacoes destas diretrizes devem ser bloqueadas em code review.
