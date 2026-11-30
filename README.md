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

- Cadastro de empresa com o primeiro usuário `ADMIN` e seed automático dos regimes `5x2`,
  `6x1` e `12x36`.
- Login com JWT e consulta do usuário autenticado (`/auth/me`).
- Isolamento multi-tenant: usuários e dados são sempre filtrados pela empresa do token.
- RBAC: `ADMIN` gerencia os cadastros da própria empresa; `EMPLOYEE` tem acesso somente leitura.
- Cadastros de departamentos, cargos e colaboradores, com vínculo a regime de trabalho e
  restrições individuais (turno preferido e dias indisponíveis).
- Regimes de trabalho parametrizáveis (dias trabalhados/descanso, horas diárias e semanais,
  interjornada, intrajornada e DSR).
- LGPD: o CPF é validado, armazenado apenas com os 11 dígitos e devolvido pela API somente
  mascarado (`***.***.***-XX`).
- Painel de fontes legais oficiais (CF/88, CLT e MTE), acessível a qualquer usuário autenticado.
- Motor puro de regras trabalhistas (sobreposição, jornada diária/semanal, intrajornada,
  interjornada, dias consecutivos, DSR e restrições individuais) com endpoint de pré-validação.
- Escalas mensais com grade por colaborador, guardrails em tempo real, publicação e trilha de
  auditoria das alterações.
- Portal do funcionário somente leitura, com visão semanal/mensal da escala publicada e
  exportação autenticada para calendário `.ics`.
- Gerador automático de escalas com OR-Tools CP-SAT, cobertura mínima, guardrails trabalhistas,
  balanceamento e benchmark de 200 colaboradores abaixo de 5 segundos.
- Frontend com abas de Colaboradores, Departamentos & Cargos, Regimes de Trabalho, Escalas,
  Usuários, Auditoria e Fontes Legais para `ADMIN`; **Minha Escala** e Fontes Legais para
  `EMPLOYEE`.

## Estrutura

```
.
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py           # autenticação e RBAC reutilizáveis
│   │   │   └── routes/           # health, auth, cadastros, escalas, auditoria, portal e validação
│   │   ├── core/                 # config, banco, segurança e validadores (CPF/CNPJ)
│   │   ├── domain/labor_rules/   # motor puro de regras trabalhistas (sem banco/FastAPI)
│   │   ├── domain/ics.py         # gerador iCalendar puro (RFC 5545)
│   │   ├── domain/schedule_generator/  # otimizador CP-SAT puro (OR-Tools)
│   │   ├── services/             # guardrails de escalas persistidas
│   │   ├── models/               # Company, User, cadastros, ShiftSchedule, ShiftAssignment e AuditLog
│   │   ├── schemas/              # contratos Pydantic por domínio
│   │   ├── legal_references.py   # catálogo curado de fontes oficiais
│   │   └── main.py
│   ├── alembic/                  # migrações
│   ├── tests/
│   ├── alembic.ini
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/                  # cliente HTTP (auth, users, cadastros, escalas, auditoria e portal)
│   │   ├── components/           # login, dashboard, cadastros, escalas, auditoria e portal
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
   - `GET/POST/PATCH/DELETE /api/v1/departments` — departamentos (somente `ADMIN`);
   - `GET/POST/PATCH/DELETE /api/v1/job-roles` — cargos (somente `ADMIN`);
   - `GET/POST/PATCH /api/v1/work-regimes` — regimes de trabalho (somente `ADMIN`);
   - `GET/POST/PATCH/DELETE /api/v1/employees` — colaboradores (somente `ADMIN`);
   - `GET /api/v1/legal-references` — fontes legais oficiais (qualquer usuário autenticado);
   - `GET/POST /api/v1/schedules` — escalas mensais (somente `ADMIN`);
   - `GET /api/v1/schedules/{id}` — escala com turnos e validação por colaborador;
   - `POST /api/v1/schedules/{id}/publish` — publica a escala após revalidar todos os turnos;
   - `POST /api/v1/schedules/{id}/generate` — gera a escala automaticamente com OR-Tools;
   - `POST /api/v1/schedules/{id}/assignments` — cria turno com guardrail;
   - `PATCH/DELETE /api/v1/schedules/{id}/assignments/{assignment_id}` — altera/remove turno;
   - `GET /api/v1/audit-logs` — trilha de auditoria (somente `ADMIN`);
   - `GET /api/v1/my-schedule/periods` — períodos publicados do colaborador autenticado;
   - `GET /api/v1/my-schedule?year=YYYY&month=MM` — escala publicada do colaborador;
   - `GET /api/v1/my-schedule/export.ics?year=YYYY&month=MM` — calendário `.ics` autenticado;
   - `POST /api/v1/schedules/validate-preview` — pré-validação de turnos (somente `ADMIN`);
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
- `EMPLOYEE` recebe `403` nas rotas administrativas (usuários, departamentos, cargos, regimes e
  colaboradores), mas pode acessar `/auth/me` e `/legal-references`.
- Senhas são armazenadas com Argon2. Em produção, defina um `JWT_SECRET_KEY` forte (o valor do
  `.env.example` é apenas para desenvolvimento).

## Cadastros, regimes e LGPD

- **Departamentos e cargos:** nome único por empresa; ao remover, os colaboradores vinculados
  ficam sem o respectivo vínculo (sem apagar o colaborador).
- **Regimes de trabalho:** a criação da empresa já cadastra `5x2` (40h/semana, 8h/dia), `6x1`
  (44h/semana, 8h/dia) e `12x36` (12h/dia, ciclo de 12h de trabalho por 36h de descanso, teto
  semanal de 48h e interjornada de 36h), com links oficiais do Planalto. É possível criar novos
  regimes e ativar/desativar os existentes.
- **Fonte legal do regime:** aceita apenas URLs absolutas `http(s)`. Esquemas como `javascript:`
  e `data:` retornam `422`; valores legados inseguros são omitidos pela API e nunca viram link
  clicável no frontend.
- **Colaboradores:** podem ser vinculados a um usuário de login da mesma empresa, mas a tabela
  `employees` é separada de `users` para não misturar autenticação com dados trabalhistas.
  `department_id`, `job_role_id`, `work_regime_id` e `user_id` são validados contra a empresa do
  token; referências de outra empresa retornam `404`.
- **CPF:** validado pelos dígitos verificadores, armazenado somente como 11 dígitos e único por
  empresa. As respostas usam `cpf_masked`; erros `422` não devolvem o valor informado.
- **Restrições:** `preferred_shift` (texto livre), `unavailable_weekdays` (0 = domingo a 6 =
  sábado) e `notes`.
- **Fontes legais:** catálogo curado em `app/legal_references.py` com CF/88 Art. 7º XIII e XV,
  CLT Arts. 66, 67, 71 e 59-A, referência ao MTE e nota sobre escala 5x2 e CCT/ACT.

## Motor de regras trabalhistas

O pacote `app/domain/labor_rules/` é puro: não importa SQLAlchemy nem FastAPI e recebe apenas
`RegimeRules`, `ShiftInput` e `EmployeeRestrictionsInput`. O endpoint
`POST /api/v1/schedules/validate-preview` carrega o regime e as restrições da empresa do token,
converte para esses tipos e devolve `is_valid` + `violations`, sem persistir nada.

Regras implementadas:

- `OVERLAPPING_SHIFTS`: turnos de trabalho não podem se sobrepor.
- `MIN_INTRAJORNADA_BREAK`: intervalo mínimo conforme a duração total do turno (>6h e >4h até 6h).
- `MAX_DAILY_HOURS` e `MAX_WEEKLY_HOURS`: horas efetivas rateadas proporcionalmente entre os
  dias locais e semanas ISO que o turno atravessa; o intervalo é distribuído na proporção da
  duração de cada trecho. O total efetivo de cada turno também é comparado ao limite diário,
  cobrindo turnos noturnos longos que ficariam abaixo do limite em cada dia isolado.
- `MIN_INTERSHIFT_REST`: descanso entre turnos consecutivos, inclusive na virada de meia-noite.
- `MAX_CONSECUTIVE_WORK_DAYS`: sequência de datas trabalhadas acima de `work_days`.
- `MIN_DSR`: janela de 7 dias consecutivos sem pausa de `min_dsr_hours` entre turnos.
- `UNAVAILABLE_WEEKDAY`: verifica todos os dias tocados pelo turno (inclusive o dia de término,
  quando a jornada atravessa a meia-noite); gera `WARNING`, sem invalidar a escala.

Turnos com `is_day_off=true` são ignorados nas regras de trabalho. Datetimes precisam ter
timezone; `end_at` deve ser posterior a `start_at` e `break_minutes` deve ser menor que a duração
bruta. As restrições da Tarefa 3 usam `0=domingo..6=sábado`; o endpoint converte para a convenção
Python (`0=segunda..6=domingo`) antes de chamar o motor.

Exemplo de requisição:

```json
{
  "work_regime_id": "00000000-0000-0000-0000-000000000000",
  "employee_id": null,
  "shifts": [
    {
      "id": "s1",
      "start_at": "2026-01-05T08:00:00-03:00",
      "end_at": "2026-01-05T17:00:00-03:00",
      "break_minutes": 60,
      "is_day_off": false
    }
  ]
}
```

## Escalas, guardrails e auditoria

- **Modelos:** `ShiftSchedule` (uma escala por empresa/ano/mês, status `DRAFT` ou `PUBLISHED`),
  `ShiftAssignment` (turno com colaborador, início, fim, intervalo, folga e observações) e
  `AuditLog` (ação, entidade, ator e snapshots antes/depois).
- **Guardrails:** ao criar ou editar um turno, o backend monta a lista resultante do colaborador
  e roda o motor da Tarefa 4. O regime vem de `employee.work_regime_id`; se não houver, usa
  `company.default_work_regime` (o seed padrão é `5x2`). Sem regime configurado, retorna `422`.
- **Período do turno:** o `start_at` precisa pertencer ao mês/ano da escala; o `end_at` pode
  avançar para o mês seguinte (turno que vira a virada).
- **Bloqueio:** violações `ERROR` retornam `422` com `message` e `violations` (código,
  severidade, artigo legal, mensagem e detalhes). `force=true` em rascunho permite salvar e
  registra `forced` e as violações na auditoria; em escala publicada, `force` é rejeitado e
  violações `ERROR` sempre bloqueiam.
- **Warnings:** `UNAVAILABLE_WEEKDAY` e demais avisos nunca bloqueiam, mas aparecem em
  `validation` na resposta e na grade.
- **Publicação:** `POST /schedules/{id}/publish` revalida todos os colaboradores com turnos na
  escala; qualquer `ERROR` bloqueia com `422`. Se válida, grava `published_at`,
  `published_by_user_id` e auditoria `PUBLISH`.
- **Auditoria:** `audit_logs` registra `CREATE`, `UPDATE`, `DELETE` e `PUBLISH` com
  `actor_user_id`, `before_data` e `after_data`. Os snapshots usam IDs e horários, sem CPF. O
  filtro `limit` aceita de 50 a 200 registros (padrão 50).
- **Frontend:** abas **Escalas** (seletor mês/ano, status, publicação, grade semanal por
  colaborador e painel para criar/editar/folga/excluir turnos) e **Auditoria** (tabela com
  data/hora, ação, entidade e resumo da alteração).

## Portal do funcionário e exportação `.ics`

- **Acesso:** `GET /my-schedule/*` usa `get_current_user` (sem exigir `ADMIN`) e resolve o
  colaborador por `(Employee.user_id, Employee.company_id)`. Não existe parâmetro
  `employee_id`; escalas `DRAFT` nunca aparecem; sem vínculo, retorna `404` com
  `Employee profile not linked to this user`.
- **Dados:** `GET /my-schedule/periods` lista apenas escalas publicadas com turnos do próprio
  colaborador, da mais recente para a mais antiga. `GET /my-schedule` devolve perfil sem CPF
  (nome, departamento, cargo e regime), dados da escala, turnos do colaborador e resumo do mês
  (`work_shifts_count`, `day_off_count`, `total_worked_minutes`).
- **`.ics`:** `GET /my-schedule/export.ics` gera um calendário RFC 5545 com `UID` determinístico,
  `DTSTART`/`DTEND` em UTC, `SUMMARY:Turno de trabalho`, intervalo/observações e evento de dia
  inteiro `Folga (DSR)`. Textos são escapados (`\\`, `;`, `,` e CR/LF), impedindo injeção de
  propriedades. A resposta usa `Content-Type: text/calendar; charset=utf-8` e
  `Content-Disposition: attachment; filename="escala-YYYY-MM.ics"`.
- **Frontend:** aba **Minha Escala** mobile-first, com seletor de períodos publicados, visão
  semanal (navegação) e mensal (lista), destaque de entrada/saída, intervalo e DSR, cards de
  resumo e download do `.ics` via `fetch` autenticado + `Blob` (token nunca vai na URL).
- Esta tarefa não cria tabelas nem migrações.

## Gerador automático com OR-Tools

- **Módulo puro:** `app/domain/schedule_generator/` usa CP-SAT e não importa SQLAlchemy/FastAPI.
  Recebe `year`, `month`, `timezone_name`, templates (`start_time`, `end_time`, intervalo e
  `min_headcount`) e candidatos com regime, indisponibilidades e turno preferido.
- **Modelo:** variáveis booleanas apenas para pares elegíveis por colaborador/dia/template;
  no máximo um turno por dia; cobertura mínima por dia/template; elegibilidade por
  `max_daily_hours` e intrajornada; incompatibilidades de interjornada (incluindo virada de
  meia-noite e 36h do `12x36`); limite semanal por semana ISO; janelas de `work_days + 1` dias;
  indisponibilidades; objetivo que minimiza turnos extras, equilibra a carga e prioriza
  `preferred_shift`.
- **Consistência:** o resultado é pós-validado pelo motor da Tarefa 4 para cada colaborador;
  qualquer violação `ERROR` levanta `InfeasibleScheduleError`.
- **Performance:** benchmark unitário de 200 colaboradores × 30 dias exige conclusão em menos
  de 5 segundos; o solver usa limite padrão de 4 segundos e 8 workers.
- **Endpoint:** `POST /api/v1/schedules/{id}/generate` (somente `ADMIN`, multi-tenant). Aceita
  `shift_templates`, `employee_ids` opcional, `replace_existing`, `include_day_offs` e
  `timezone`. Escala publicada → `409`; inviável → `422` sem alterar turnos; sucesso persiste
  turnos/folgas atomicamente e grava auditoria `GENERATE` com contagens e `elapsed_ms`, sem CPF.
- **Frontend:** botão **Gerar automaticamente** em escalas `DRAFT`, modal com modelos de turno
  editáveis, opções de substituir turnos/incluir DSR, feedback de tempo/quantidade e recarga
  imediata da grade.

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
- **CPF mascarado na API:** o valor completo só existe no banco; respostas e erros nunca o
  expõem, reduzindo o risco de vazamento em logs e ferramentas de observabilidade.
- **Seed de regimes na criação da empresa:** garante que toda empresa já possa montar escalas
  sem depender de configuração manual.
- **Monorepo `backend/` + `frontend/`:** separação clara mantendo um único repositório.
