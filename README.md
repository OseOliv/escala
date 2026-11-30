# Escala — Gestão de Escalas Trabalhistas

Plataforma web para empresas gerenciarem, automatizarem e auditarem escalas de trabalho,
com foco nas regras trabalhistas brasileiras (CLT e Constituição Federal).

> **Aviso:** esta plataforma é uma ferramenta de apoio à gestão de escalas e **não substitui
> assessoria jurídica ou convenções coletivas**.

## Stack

- **Backend:** FastAPI (Python 3.12+), SQLAlchemy 2.0 (síncrono), Alembic, Pydantic v2 +
  pydantic-settings, pytest + httpx, ruff.
- **Frontend:** Vue 3 (Composition API) + TypeScript + Vite + Tailwind CSS 4 + Vitest.
- **Banco:** PostgreSQL 16 (Docker Compose).
- **CI:** GitHub Actions (lint + testes no backend; type-check + testes + build no frontend).

## Estrutura

```
.
├── backend/
│   ├── app/
│   │   ├── api/routes/       # rotas da API
│   │   ├── core/             # configuração e banco
│   │   └── main.py           # aplicação FastAPI
│   ├── alembic/              # migrações
│   ├── tests/
│   ├── alembic.ini
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/              # cliente HTTP
│   │   ├── App.vue
│   │   └── main.ts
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
   - `GET /docs` — documentação interativa.

   As configurações são lidas de `backend/.env` ou do `.env` da raiz do projeto.

4. Frontend (em outro terminal):

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

   O app fica em `http://localhost:5173`. A URL da API vem de `VITE_API_URL`; se não
   definida, usa `http://localhost:8000`. Para sobrescrever, crie `frontend/.env`:

   ```bash
   VITE_API_URL=http://localhost:8000
   ```

## Testes e qualidade

Backend:

```bash
cd backend
source .venv/bin/activate
ruff check .
ruff format --check .
pytest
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

- **Backend:** `ruff check`, `ruff format --check` e `pytest`;
- **Frontend:** `npm run type-check`, `npm test` e `npm run build`.

## Decisões técnicas

- **SQLAlchemy síncrono:** escolhido por simplicidade e consistência com o restante do MVP.
- **Tailwind CSS 4 via plugin do Vite:** configuração enxuta, sem arquivo de config extra.
- **Monorepo `backend/` + `frontend/`:** separação clara mantendo um único repositório.
