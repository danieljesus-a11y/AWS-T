# Ativadores por Glob Pattern

> **Tipo:** Conditional (ativado por glob pattern de arquivo)
> Estas regras sao ativadas automaticamente quando o agente trabalha com
> arquivos que correspondem aos patterns definidos.

---

## Patterns e Regras

### `*.tsx` / `*.jsx` - Componentes React

**Ativado quando:** O agente cria ou edita arquivos `.tsx` ou `.jsx`

**Regras:**
- Usar functional components (nunca class components).
- Props tipadas com interface (nunca `any`).
- Hooks customizados para logica complexa (extrair de componentes).
- Componentes devem ter no maximo 150 linhas.
- Separar logica de apresentacao (container/presenter ou hooks).
- Acessibilidade: atributos ARIA obrigatorios em elementos interativos.
- Testes com Testing Library (nao Enzyme).

```tsx
// CORRETO
interface ButtonProps {
  label: string;
  onClick: () => void;
  disabled?: boolean;
}

export const Button: React.FC<ButtonProps> = ({ label, onClick, disabled }) => (
  <button onClick={onClick} disabled={disabled} aria-label={label}>
    {label}
  </button>
);
```

---

### `*.pas` / `*.dfm` - Delphi/Pascal

**Ativado quando:** O agente cria ou edita arquivos `.pas` ou `.dfm`

**Regras:**
- Prefixo `T` para classes, `I` para interfaces, `E` para exceptions.
- Units organizadas: interface, implementation, initialization, finalization.
- Liberar memoria: try/finally com Free.
- Usar interfaces para desacoplamento.
- Naming: PascalCase para metodos e propriedades.

```pascal
// CORRETO
type
  IRepository = interface
    function FindById(const AId: Integer): TEntity;
  end;

  TRepository = class(TInterfacedObject, IRepository)
  public
    function FindById(const AId: Integer): TEntity;
  end;
```

---

### `*.py` - Python

**Ativado quando:** O agente cria ou edita arquivos `.py`

**Regras:**
- Type hints obrigatorios em funcoes publicas.
- Docstrings no formato Google style.
- Usar dataclasses ou Pydantic para modelos.
- Async/await para I/O bound operations.
- Virtual environments obrigatorios (poetry ou pip + venv).

```python
# CORRETO
from dataclasses import dataclass

@dataclass
class User:
    """Represents a system user."""
    id: str
    name: str
    email: str

def find_user(user_id: str) -> User | None:
    """Find a user by their unique identifier.

    Args:
        user_id: The unique identifier of the user.

    Returns:
        The user if found, None otherwise.
    """
    ...
```

---

### `*.tf` / `*.tfvars` - Terraform

**Ativado quando:** O agente cria ou edita arquivos Terraform

**Regras:**
- Modulos reutilizaveis para recursos repetidos.
- Variables com descricao e tipo explicito.
- Outputs para valores necessarios por outros modulos.
- Remote state obrigatorio (S3 + DynamoDB lock).
- Tags padrao em todos os recursos.

---

### `Dockerfile` / `docker-compose*.yml`

**Ativado quando:** O agente trabalha com Docker

**Regras:**
- Multi-stage builds para reducao de imagem.
- Nao rodar como root (usar USER).
- .dockerignore configurado.
- Health checks definidos.
- Versoes fixas de imagens base (nunca `latest`).

---

### `*.test.*` / `*.spec.*` - Arquivos de Teste

**Ativado quando:** O agente cria ou edita arquivos de teste

**Regras:**
- Arrange-Act-Assert (AAA) pattern.
- Nomes descritivos: `should_[esperado]_when_[condicao]`.
- Um assert por teste (preferencialmente).
- Mocks resetados entre testes.
- Fixtures para dados repetidos.
- Nao testar implementacao, testar comportamento.

---

## Como Adicionar Novos Patterns

Para adicionar um novo pattern condicional:

1. Defina o glob pattern.
2. Descreva as regras especificas.
3. Adicione exemplos de codigo correto e incorreto.
4. Documente a justificativa de cada regra.
