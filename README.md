# Escala — Gestão de Escalas Trabalhistas

Plataforma web para empresas gerenciarem, automatizarem e auditarem escalas de trabalho,
com foco nas regras trabalhistas brasileiras (CLT e Constituição Federal).

> **Aviso:** esta plataforma é uma ferramenta de apoio à gestão de escalas e **não substitui
> assessoria jurídica ou convenções coletivas**.

## Stack

- **Backend:** FastAPI (Python 3.12+), SQLAlchemy 2.0 (síncrono), Alembic, Pydantic v2 +
  pydantic-settings, JWT (PyJWT) + Argon2 (`pwdlib`), pytest + httpx, ruff.
- **Frontend:** Vue 3 (Composition API) + TypeScript + Vite + Tailwind CSS 4 + Vitest.
- **Banco:** PostgreSQL 16 (Docker Compose).
- **CI:** GitHub Actions (lint + migrações + testes no backend; type-check + testes + build no
  frontend).

## Funcionalidades desta etapa

- Cadastro de empresa com o primeiro usuário `ADMIN`.
- Login com JWT e consulta do usuário autenticado (`/auth/me`).
- Isolamento multi-tenant: usuários e dados são sempre filtrados pela empresa do token.
- RBAC: `ADMIN` gerencia usuários da própria empresa; `EMPLOYEE` tem acesso somente leitura.
- Tela de login/cadastro e painel de usuários no frontend.

## Estrutura

```
.
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py           # autenticação e RBAC reutilizáveis
│   │   │   └── routes/           # health, auth e users
│   │   ├── core/                 # config, banco e segurança (JWT/senha)
│   │   ├── models/               # Company e User
│   │   ├── schemas/              # contratos Pydantic
│   │   └── main.py
│   ├── alembic/                  # migrações
│   ├── tests/
│   ├── alembic.ini
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/                  # cliente HTTP (auth e users)
│   │   ├── components/           # telas de login, dashboard e usuários
│   │   ├── stores/               # estado de autenticação
│   │   ├── App.vue
│   │   └── main.ts
│   ├── .env.example
│   ├── index.html
│   ├── vite.config.ts
│   └── package.json
├── .github/workflows/ci.yml
├── docker-compose.yml
└── .env.example
```

## Pré-requisitos

- Python 3.12+
- Node.js 22+
- Docker e Docker Compose

## Setup local

1. Copie as variáveis de ambiente:

   ```bash
   cp .env.example .env
   ```

2. Suba o PostgreSQL:

   ```bash
   docker compose up -d db
   docker compose ps
   ```

   O healthcheck do serviço `db` confirma quando o banco está pronto.

3. Backend:

   ```bash
   cd backend
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   alembic upgrade head
   uvicorn app.main:app --reload
   ```

   A API fica em `http://localhost:8000`:
   - `GET /health` — status da API;
   - `GET /health/db` — conectividade com o PostgreSQL;
   - `POST /api/v1/auth/register-company` — cria empresa + admin;
   - `POST /api/v1/auth/login` — autentica e retorna o JWT;
   - `GET /api/v1/auth/me` — usuário autenticado;
   - `GET/POST /api/v1/users` — gestão de usuários (somente `ADMIN`);
   - `GET /docs` — documentação interativa.

   As configurações são lidas de `backend/.env` ou do `.env` da raiz do projeto.

4. Frontend (em outro terminal):

   ```bash
   cd frontend
   npm install
   cp .env.example .env   # opcional; o padrão já aponta para localhost:8000
   npm run dev
   ```

   O app fica em `http://localhost:5173`.

## Autenticação e perfis

- O cadastro de empresa (`register-company`) cria a empresa e o primeiro usuário `ADMIN` de
  forma atômica, retornando o token JWT.
- O token contém `sub` (usuário), `company_id`, `role` e `exp`; o backend sempre revalida o
  usuário e a empresa no banco antes de autorizar.
- `ADMIN` pode listar e criar usuários **da própria empresa**. O `company_id` do payload é
  rejeitado: ele vem sempre do token.
- `EMPLOYEE` recebe `403` nas rotas de gestão de usuários e pode acessar `/auth/me`.
- Senhas são armazenadas com Argon2. Em produção, defina um `JWT_SECRET_KEY` forte (o valor do
  `.env.example` é apenas para desenvolvimento).

## Testes e qualidade

Backend:

```bash
cd backend
source .venv/bin/activate
ruff check .
ruff format --check .
pytest
```

Os testes usam SQLite em memória por padrão. Para rodar contra PostgreSQL, crie um banco de
teste e informe `TEST_DATABASE_URL`:

```bash
TEST_DATABASE_URL=postgresql+psycopg://escala:escala@localhost:5432/escala_test pytest
```

Frontend:

```bash
cd frontend
npm run type-check
npm test
npm run build
```

## Migrações (Alembic)

```bash
cd backend
source .venv/bin/activate
alembic revision --autogenerate -m "descrição da migração"
alembic upgrade head
```

## CI

O workflow `.github/workflows/ci.yml` roda em pull requests e pushes para `main`:

- **Backend:** `ruff check`, `ruff format --check`, migrações (`upgrade`/`downgrade`/`upgrade`
  + `alembic check`), smoke test de `/health` e `/health/db` com PostgreSQL e `pytest`;
- **Frontend:** `npm run type-check`, `npm test` e `npm run build`.

## Decisões técnicas

- **SQLAlchemy síncrono:** escolhido por simplicidade e consistência com o restante do MVP.
- **JWT + Argon2:** `PyJWT` para tokens e `pwdlib[argon2]` para hash de senha, evitando o
  `passlib` (problemas de manutenção no Python 3.12+).
- **Tailwind CSS 4 via plugin do Vite:** configuração enxuta, sem arquivo de config extra.
- **Monorepo `backend/` + `frontend/`:** separação clara mantendo um único repositório.
