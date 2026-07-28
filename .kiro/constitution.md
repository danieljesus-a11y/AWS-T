# Constitution - DNA Inegociavel da Engenharia

> Este documento define os principios fundamentais e inegociaveis que governam toda a engenharia deste repositorio. Nenhuma decisao tecnica, de processo ou de arquitetura pode violar estas regras.

---

## 1. Principios Fundamentais

### 1.1 Seguranca em Primeiro Lugar
- Nenhum codigo vai para producao sem passar por varredura de seguranca (OWASP).
- Secrets NUNCA sao commitados no repositorio.
- Toda dependencia externa deve ser auditada antes da adocao.

### 1.2 Qualidade Inegociavel
- Cobertura minima de testes: **80%** para codigo novo.
- Todo PR deve ter pelo menos **1 revisor aprovado**.
- Codigo sem testes nao e aceito em branches protegidas.

### 1.3 Documentacao como Codigo
- Toda funcionalidade deve ter seu ciclo documental completo (requirements -> design -> tasks).
- APIs devem ter contratos documentados antes da implementacao.
- Decisoes arquiteturais devem ser registradas como ADRs.

### 1.4 Automacao Maxima
- Testes sao executados automaticamente apos cada tarefa.
- Validacoes de seguranca sao pre-escrita (antes do commit).
- CI/CD e obrigatorio para qualquer deploy.

---

## 2. Padroes de Codigo

### 2.1 Nomenclatura
- Variaveis e funcoes: `camelCase`
- Classes e tipos: `PascalCase`
- Constantes: `UPPER_SNAKE_CASE`
- Arquivos: `kebab-case`

### 2.2 Estrutura de Commits
```
<tipo>(<escopo>): <descricao curta>

<corpo opcional>

<rodape opcional>
```

Tipos permitidos: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `ci`

### 2.3 Branching
- `main` - producao, protegida
- `develop` - integracao
- `feature/<nome>` - funcionalidades
- `fix/<nome>` - correcoes
- `hotfix/<nome>` - correcoes urgentes em producao

---

## 3. Governanca

### 3.1 Ciclo de Vida de Funcionalidades
1. **Requisitos** documentados em `specs/<feature>/requirements.md`
2. **Design** tecnico em `specs/<feature>/design.md`
3. **Tarefas** atomicas em `specs/<feature>/tasks.md`
4. **Implementacao** com TDD
5. **Revisao** por pares
6. **Deploy** automatizado

### 3.2 Classificacao de Iniciativas
| Tipo | Estimativa | Estrutura |
|------|-----------|-----------|
| Funcionalidade Simples | Ate 80h | `specs/<nome>/` com requirements, design, tasks |
| Modulo Complexo / Epico | Acima de 80h | `specs/<nome>/` com epic-requirements, epic-design + sub-funcionalidades |

---

## 4. Compliance e Regulatorio

- Todo dado pessoal deve seguir LGPD/GDPR.
- Logs nao devem conter dados sensiveis.
- Acessos devem seguir o principio do menor privilegio.
- Auditoria de acesso deve ser mantida por no minimo 12 meses.

---

> **Este documento so pode ser alterado com aprovacao unanime dos tech leads do projeto.**
