from datetime import UTC, datetime

from fastapi.testclient import TestClient

VALID_CPF = "52998224725"
SECOND_CPF = "11144477735"


def register_company(client: TestClient, name: str, cnpj: str, email: str) -> dict:
    response = client.post(
        "/api/v1/auth/register-company",
        json={
            "company_name": name,
            "cnpj": cnpj,
            "admin_name": f"Admin {name}",
            "admin_email": email,
            "password": "senha-segura-123",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(company: dict) -> dict[str, str]:
    return {"Authorization": f"Bearer {company['access_token']}"}


def create_employee_user(client: TestClient, company: dict, email: str) -> dict:
    response = client.post(
        "/api/v1/users",
        headers=auth_headers(company),
        json={
            "name": "Colaborador Login",
            "email": email,
            "password": "senha-segura-123",
            "role": "EMPLOYEE",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def login(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "senha-segura-123"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def create_named_resource(client: TestClient, company: dict, path: str, name: str) -> dict:
    response = client.post(
        f"/api/v1/{path}",
        headers=auth_headers(company),
        json={"name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_employee(
    client: TestClient,
    company: dict,
    *,
    name: str,
    cpf: str,
    user_id: str | None = None,
    department_id: str | None = None,
    job_role_id: str | None = None,
) -> dict:
    payload: dict = {"name": name, "cpf": cpf}
    if user_id is not None:
        payload["user_id"] = user_id
    if department_id is not None:
        payload["department_id"] = department_id
    if job_role_id is not None:
        payload["job_role_id"] = job_role_id
    response = client.post(
        "/api/v1/employees",
        headers=auth_headers(company),
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_schedule(client: TestClient, company: dict, year: int = 2026, month: int = 1) -> dict:
    response = client.post(
        "/api/v1/schedules",
        headers=auth_headers(company),
        json={"year": year, "month": month, "name": f"Escala {month}/{year}"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def assignment_payload(
    employee_id: str,
    start_at: datetime,
    end_at: datetime,
    *,
    break_minutes: int = 60,
    is_day_off: bool = False,
    notes: str | None = None,
) -> dict:
    return {
        "employee_id": employee_id,
        "start_at": start_at.isoformat(),
        "end_at": end_at.isoformat(),
        "break_minutes": break_minutes,
        "is_day_off": is_day_off,
        "notes": notes,
    }


def add_assignment(
    client: TestClient,
    company: dict,
    schedule_id: str,
    payload: dict,
) -> dict:
    response = client.post(
        f"/api/v1/schedules/{schedule_id}/assignments",
        headers=auth_headers(company),
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


def publish_schedule(client: TestClient, company: dict, schedule_id: str) -> dict:
    response = client.post(
        f"/api/v1/schedules/{schedule_id}/publish",
        headers=auth_headers(company),
    )
    assert response.status_code == 200, response.text
    return response.json()


def setup_published_team(
    client: TestClient,
    *,
    notes: str | None = None,
) -> dict:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    user = create_employee_user(client, company, "maria@a.com")
    department = create_named_resource(client, company, "departments", "Operações")
    job_role = create_named_resource(client, company, "job-roles", "Atendente")
    maria = create_employee(
        client,
        company,
        name="Maria Silva",
        cpf=VALID_CPF,
        user_id=user["id"],
        department_id=department["id"],
        job_role_id=job_role["id"],
    )
    joao = create_employee(client, company, name="João Souza", cpf=SECOND_CPF)
    schedule = create_schedule(client, company)
    maria_work = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            maria["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
            notes=notes,
        ),
    )
    joao_work = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            joao["id"],
            datetime(2026, 1, 6, 8, tzinfo=UTC),
            datetime(2026, 1, 6, 17, tzinfo=UTC),
        ),
    )
    maria_day_off = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            maria["id"],
            datetime(2026, 1, 7, 0, tzinfo=UTC),
            datetime(2026, 1, 7, 23, 59, tzinfo=UTC),
            break_minutes=0,
            is_day_off=True,
        ),
    )
    publish_schedule(client, company, schedule["id"])
    employee_token = login(client, "maria@a.com")
    return {
        "company": company,
        "employee_token": employee_token,
        "maria": maria,
        "joao": joao,
        "schedule": schedule,
        "maria_work": maria_work["assignment"],
        "joao_work": joao_work["assignment"],
        "maria_day_off": maria_day_off["assignment"],
    }


def my_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_my_schedule_returns_only_own_published_assignments(client: TestClient) -> None:
    setup = setup_published_team(client)
    headers = my_headers(setup["employee_token"])

    periods = client.get("/api/v1/my-schedule/periods", headers=headers)
    assert periods.status_code == 200, periods.text
    assert len(periods.json()) == 1
    assert periods.json()[0]["schedule_id"] == setup["schedule"]["id"]

    response = client.get(
        "/api/v1/my-schedule",
        headers=headers,
        params={"year": 2026, "month": 1},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["employee"] == {
        "employee_name": "Maria Silva",
        "department_name": "Operações",
        "job_role_name": "Atendente",
        "work_regime_name": "5x2",
    }
    assert body["schedule"]["schedule_id"] == setup["schedule"]["id"]
    assert body["schedule"]["year"] == 2026
    assert body["schedule"]["month"] == 1
    assert body["schedule"]["published_at"] is not None

    assignment_ids = {assignment["id"] for assignment in body["assignments"]}
    assert assignment_ids == {setup["maria_work"]["id"], setup["maria_day_off"]["id"]}
    assert setup["joao_work"]["id"] not in assignment_ids
    assert [assignment["start_at"] for assignment in body["assignments"]] == sorted(
        assignment["start_at"] for assignment in body["assignments"]
    )
    assert body["summary"] == {
        "work_shifts_count": 1,
        "day_off_count": 1,
        "total_worked_minutes": 480,
    }

    raw = response.text
    assert VALID_CPF not in raw
    assert "***.***.***-25" not in raw
    assert "João Souza" not in raw

    with_colleague_id = client.get(
        "/api/v1/my-schedule",
        headers=headers,
        params={"year": 2026, "month": 1, "employee_id": setup["joao"]["id"]},
    )
    assert with_colleague_id.status_code == 200
    assert {
        assignment["id"] for assignment in with_colleague_id.json()["assignments"]
    } == assignment_ids


def test_periods_are_ordered_from_most_recent(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    user = create_employee_user(client, company, "maria@a.com")
    maria = create_employee(
        client,
        company,
        name="Maria Silva",
        cpf=VALID_CPF,
        user_id=user["id"],
    )
    january = create_schedule(client, company, year=2026, month=1)
    february = create_schedule(client, company, year=2026, month=2)
    add_assignment(
        client,
        company,
        january["id"],
        assignment_payload(
            maria["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
        ),
    )
    add_assignment(
        client,
        company,
        february["id"],
        assignment_payload(
            maria["id"],
            datetime(2026, 2, 5, 8, tzinfo=UTC),
            datetime(2026, 2, 5, 17, tzinfo=UTC),
        ),
    )
    publish_schedule(client, company, january["id"])
    publish_schedule(client, company, february["id"])

    response = client.get(
        "/api/v1/my-schedule/periods",
        headers=my_headers(login(client, "maria@a.com")),
    )

    assert response.status_code == 200, response.text
    assert [period["month"] for period in response.json()] == [2, 1]


def test_draft_schedule_is_hidden_from_employee(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    user = create_employee_user(client, company, "maria@a.com")
    maria = create_employee(
        client,
        company,
        name="Maria Silva",
        cpf=VALID_CPF,
        user_id=user["id"],
    )
    schedule = create_schedule(client, company)
    add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            maria["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
        ),
    )
    headers = my_headers(login(client, "maria@a.com"))

    assert client.get("/api/v1/my-schedule/periods", headers=headers).json() == []

    detail = client.get(
        "/api/v1/my-schedule",
        headers=headers,
        params={"year": 2026, "month": 1},
    )
    assert detail.status_code == 404
    assert detail.json()["detail"] == "Published schedule not found"

    export = client.get(
        "/api/v1/my-schedule/export.ics",
        headers=headers,
        params={"year": 2026, "month": 1},
    )
    assert export.status_code == 404


def test_employee_without_profile_returns_clear_404(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    create_employee_user(client, company, "sem-perfil@a.com")
    headers = my_headers(login(client, "sem-perfil@a.com"))

    for path in (
        "/api/v1/my-schedule/periods",
        "/api/v1/my-schedule?year=2026&month=1",
        "/api/v1/my-schedule/export.ics?year=2026&month=1",
    ):
        response = client.get(path, headers=headers)
        assert response.status_code == 404
        assert response.json()["detail"] == "Employee profile not linked to this user"


def test_my_schedule_is_company_isolated(client: TestClient) -> None:
    setup_a = setup_published_team(client)
    company_b = register_company(client, "Empresa B", "22.333.444/0001-81", "admin@b.com")
    user_b = create_employee_user(client, company_b, "bia@b.com")
    bia = create_employee(
        client,
        company_b,
        name="Bia Lima",
        cpf=VALID_CPF,
        user_id=user_b["id"],
    )
    schedule_b = create_schedule(client, company_b)
    bia_work = add_assignment(
        client,
        company_b,
        schedule_b["id"],
        assignment_payload(
            bia["id"],
            datetime(2026, 1, 8, 8, tzinfo=UTC),
            datetime(2026, 1, 8, 17, tzinfo=UTC),
        ),
    )
    publish_schedule(client, company_b, schedule_b["id"])

    headers_a = my_headers(setup_a["employee_token"])
    headers_b = my_headers(login(client, "bia@b.com"))

    periods_a = client.get("/api/v1/my-schedule/periods", headers=headers_a).json()
    periods_b = client.get("/api/v1/my-schedule/periods", headers=headers_b).json()
    assert [period["schedule_id"] for period in periods_a] == [setup_a["schedule"]["id"]]
    assert [period["schedule_id"] for period in periods_b] == [schedule_b["id"]]

    detail_a = client.get(
        "/api/v1/my-schedule",
        headers=headers_a,
        params={"year": 2026, "month": 1},
    ).json()
    assert {assignment["id"] for assignment in detail_a["assignments"]} == {
        setup_a["maria_work"]["id"],
        setup_a["maria_day_off"]["id"],
    }
    assert bia_work["assignment"]["id"] not in {
        assignment["id"] for assignment in detail_a["assignments"]
    }

    export_a = client.get(
        "/api/v1/my-schedule/export.ics",
        headers=headers_a,
        params={"year": 2026, "month": 1},
    )
    assert f"UID:{setup_a['maria_work']['id']}@escala" in export_a.text
    assert f"UID:{bia_work['assignment']['id']}@escala" not in export_a.text


def test_export_ics_contains_own_events_and_no_sensitive_data(client: TestClient) -> None:
    setup = setup_published_team(client)
    headers = my_headers(setup["employee_token"])

    response = client.get(
        "/api/v1/my-schedule/export.ics",
        headers=headers,
        params={"year": 2026, "month": 1},
    )

    assert response.status_code == 200, response.text
    content_type = response.headers["content-type"]
    assert content_type.startswith("text/calendar")
    assert "charset=utf-8" in content_type
    assert 'filename="escala-2026-01.ics"' in response.headers["content-disposition"]

    body = response.text
    assert body.startswith("BEGIN:VCALENDAR\r\n")
    assert body.endswith("END:VCALENDAR\r\n")
    assert f"UID:{setup['maria_work']['id']}@escala" in body
    assert f"UID:{setup['maria_day_off']['id']}@escala" in body
    assert f"UID:{setup['joao_work']['id']}@escala" not in body
    assert "SUMMARY:Turno de trabalho" in body
    assert "SUMMARY:Folga (DSR)" in body
    assert VALID_CPF not in body
    assert "***.***.***-25" not in body


def test_export_ics_escapes_crlf_and_special_characters(client: TestClient) -> None:
    setup = setup_published_team(client, notes="Linha 1\r\nBEGIN:VALARM\nA; B, C\\D")
    headers = my_headers(setup["employee_token"])

    response = client.get(
        "/api/v1/my-schedule/export.ics",
        headers=headers,
        params={"year": 2026, "month": 1},
    )

    assert response.status_code == 200, response.text
    body = response.text
    assert "\r\nBEGIN:VALARM" not in body
    assert "\\nBEGIN:VALARM" in body
    assert "A\\; B\\, C\\\\D" in body


def test_employee_cannot_access_admin_schedule_routes(client: TestClient) -> None:
    setup = setup_published_team(client)
    headers = my_headers(setup["employee_token"])

    assert client.get("/api/v1/schedules", headers=headers).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=headers).status_code == 403
    assert (
        client.post(
            f"/api/v1/schedules/{setup['schedule']['id']}/publish",
            headers=headers,
        ).status_code
        == 403
    )


def test_my_schedule_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/my-schedule/periods")
    assert response.status_code == 401
