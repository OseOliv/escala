from collections import defaultdict
from datetime import UTC, datetime, timedelta, timezone

from fastapi.testclient import TestClient

VALID_CPF = "52998224725"
BRT = timezone(timedelta(hours=-3))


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


def create_employee(
    client: TestClient,
    company: dict,
    *,
    name: str,
    cpf: str | None = None,
    is_active: bool = True,
    restrictions: dict | None = None,
    work_regime_id: str | None = None,
) -> dict:
    payload: dict = {"name": name, "is_active": is_active}
    if cpf is not None:
        payload["cpf"] = cpf
    if restrictions is not None:
        payload["restrictions"] = restrictions
    if work_regime_id is not None:
        payload["work_regime_id"] = work_regime_id
    response = client.post(
        "/api/v1/employees",
        headers=auth_headers(company),
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_work_regime(
    client: TestClient,
    company: dict,
    *,
    max_daily_hours: str = "8.00",
    max_weekly_hours: str = "99.00",
    min_intershift_hours: int = 11,
    work_days: int = 31,
) -> dict:
    response = client.post(
        "/api/v1/work-regimes",
        headers=auth_headers(company),
        json={
            "name": "Flex",
            "work_days": work_days,
            "off_days": 0,
            "max_daily_hours": max_daily_hours,
            "max_weekly_hours": max_weekly_hours,
            "min_intershift_hours": min_intershift_hours,
            "min_intrajornada_minutes_over_6h": 60,
            "min_intrajornada_minutes_4h_to_6h": 15,
            "min_dsr_hours": 24,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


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


def create_schedule(client: TestClient, company: dict) -> dict:
    response = client.post(
        "/api/v1/schedules",
        headers=auth_headers(company),
        json={"year": 2026, "month": 1, "name": "Escala de Janeiro"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def add_manual_assignment(
    client: TestClient,
    company: dict,
    schedule: dict,
    employee_id: str,
    *,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
) -> dict:
    start = start_at or datetime(2026, 1, 5, 8, tzinfo=UTC)
    end = end_at or datetime(2026, 1, 5, 17, tzinfo=UTC)
    response = client.post(
        f"/api/v1/schedules/{schedule['id']}/assignments",
        headers=auth_headers(company),
        json={
            "employee_id": employee_id,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
            "break_minutes": 60,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["assignment"]


def template_payload(
    name: str = "Manhã",
    start_time: str = "08:00",
    end_time: str = "17:00",
    break_minutes: int = 60,
    min_headcount: int = 1,
) -> dict:
    return {
        "name": name,
        "start_time": start_time,
        "end_time": end_time,
        "break_minutes": break_minutes,
        "min_headcount": min_headcount,
    }


def generate(
    client: TestClient,
    company: dict,
    schedule_id: str,
    *,
    templates: list[dict] | None = None,
    **overrides,
):
    payload = {
        "shift_templates": templates or [template_payload()],
        "replace_existing": True,
        "include_day_offs": True,
        "timezone": "America/Sao_Paulo",
        **overrides,
    }
    return client.post(
        f"/api/v1/schedules/{schedule_id}/generate",
        headers=auth_headers(company),
        json=payload,
    )


def setup_company_with_employees(
    client: TestClient,
    count: int = 7,
    *,
    cpf_first: bool = False,
) -> tuple[dict, dict, list[dict]]:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    employees = [
        create_employee(
            client,
            company,
            name=f"Colaborador {index}",
            cpf=VALID_CPF if cpf_first and index == 0 else None,
        )
        for index in range(count)
    ]
    schedule = create_schedule(client, company)
    return company, schedule, employees


def test_generate_persists_assignments_day_offs_and_audit(client: TestClient) -> None:
    company, schedule, employees = setup_company_with_employees(client, cpf_first=True)
    manual = add_manual_assignment(client, company, schedule, employees[0]["id"])

    response = generate(client, company, schedule["id"])

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["solver_status"] in {"OPTIMAL", "FEASIBLE"}
    assert body["elapsed_ms"] >= 0
    assert body["employee_count"] == 7
    assert body["generated_count"] == 31
    assert body["day_off_count"] == 7 * 31 - 31
    assert body["schedule"]["status"] == "DRAFT"
    assert len(body["schedule"]["assignments"]) == 7 * 31

    assignments = body["schedule"]["assignments"]
    assert manual["id"] not in {assignment["id"] for assignment in assignments}
    work_assignments = [assignment for assignment in assignments if not assignment["is_day_off"]]
    assert len(work_assignments) == 31
    coverage = defaultdict(int)
    for assignment in work_assignments:
        coverage[assignment["start_at"][:10]] += 1
    assert all(coverage[f"2026-01-{day:02d}"] >= 1 for day in range(1, 32))
    assert all(validation["is_valid"] for validation in body["schedule"]["validation"])
    assert VALID_CPF not in response.text

    logs = client.get(
        "/api/v1/audit-logs",
        headers=auth_headers(company),
        params={"entity_type": "shift_schedule"},
    ).json()
    generate_log = next(log for log in logs if log["action"] == "GENERATE")
    assert generate_log["after_data"]["generated_count"] == 31
    assert generate_log["after_data"]["day_off_count"] == 7 * 31 - 31
    assert generate_log["after_data"]["employee_count"] == 7
    assert generate_log["after_data"]["elapsed_ms"] >= 0
    assert generate_log["after_data"]["solver_status"] in {"OPTIMAL", "FEASIBLE"}


def test_generate_can_skip_day_offs(client: TestClient) -> None:
    company, schedule, _employees = setup_company_with_employees(client)

    response = generate(client, company, schedule["id"], include_day_offs=False)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["day_off_count"] == 0
    assert all(not assignment["is_day_off"] for assignment in body["schedule"]["assignments"])
    assert len(body["schedule"]["assignments"]) == 31


def test_generate_is_infeasible_and_keeps_existing_assignments(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    employee = create_employee(client, company, name="Único")
    manual = add_manual_assignment(client, company, schedule, employee["id"])

    response = generate(client, company, schedule["id"])

    assert response.status_code == 422, response.text
    assert "Não foi possível gerar uma escala viável" in response.json()["detail"]

    detail = client.get(
        f"/api/v1/schedules/{schedule['id']}",
        headers=auth_headers(company),
    )
    assert [assignment["id"] for assignment in detail.json()["assignments"]] == [manual["id"]]


def test_generate_rejects_published_schedule(client: TestClient) -> None:
    company, schedule, _employees = setup_company_with_employees(client)
    generated = generate(client, company, schedule["id"])
    assert generated.status_code == 200, generated.text

    published = client.post(
        f"/api/v1/schedules/{schedule['id']}/publish",
        headers=auth_headers(company),
    )
    assert published.status_code == 200, published.text

    blocked = generate(client, company, schedule["id"])
    assert blocked.status_code == 409
    assert "published" in blocked.json()["detail"]


def test_generate_is_multi_tenant(client: TestClient) -> None:
    company_a, schedule_a, _employees_a = setup_company_with_employees(client)
    company_b = register_company(client, "Empresa B", "22.333.444/0001-81", "admin@b.com")
    employee_b = create_employee(client, company_b, name="Colaborador B")

    cross_schedule = generate(client, company_b, schedule_a["id"])
    assert cross_schedule.status_code == 404

    cross_employee = generate(
        client,
        company_a,
        schedule_a["id"],
        employee_ids=[employee_b["id"]],
    )
    assert cross_employee.status_code == 404


def test_generate_requires_admin(client: TestClient) -> None:
    company, schedule, _employees = setup_company_with_employees(client)
    create_employee_user(client, company, "func@a.com")
    token = login(client, "func@a.com")

    response = client.post(
        f"/api/v1/schedules/{schedule['id']}/generate",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "shift_templates": [template_payload()],
            "replace_existing": True,
            "include_day_offs": True,
            "timezone": "America/Sao_Paulo",
        },
    )
    assert response.status_code == 403


def test_generate_replace_false_rejects_invalid_combination(client: TestClient) -> None:
    company, schedule, employees = setup_company_with_employees(client)
    manual = [
        add_manual_assignment(client, company, schedule, employee["id"]) for employee in employees
    ]

    response = generate(
        client,
        company,
        schedule["id"],
        replace_existing=False,
    )

    assert response.status_code == 422, response.text
    body = response.json()
    assert "escala combinada" in body["message"].lower()
    codes = {violation["code"] for violation in body["violations"]}
    assert "OVERLAPPING_SHIFTS" in codes

    detail = client.get(
        f"/api/v1/schedules/{schedule['id']}",
        headers=auth_headers(company),
    )
    assert {assignment["id"] for assignment in detail.json()["assignments"]} == {
        assignment["id"] for assignment in manual
    }


def test_generate_replace_false_allows_valid_combination(client: TestClient) -> None:
    company, schedule, employees = setup_company_with_employees(client, count=8)
    manual = add_manual_assignment(client, company, schedule, employees[7]["id"])
    selected_ids = [employee["id"] for employee in employees[:7]]

    response = generate(
        client,
        company,
        schedule["id"],
        employee_ids=selected_ids,
        replace_existing=False,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["employee_count"] == 7
    assert body["generated_count"] == 31
    assert body["day_off_count"] == 186
    assert len(body["schedule"]["assignments"]) == 31 + 186 + 1
    assert manual["id"] in {assignment["id"] for assignment in body["schedule"]["assignments"]}
    assert all(validation["is_valid"] for validation in body["schedule"]["validation"])


def test_generate_replace_false_filters_day_off_on_existing_work(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    flex = create_work_regime(client, company)
    employee0 = create_employee(
        client,
        company,
        name="Colaborador 0",
        restrictions={"unavailable_weekdays": [0]},
        work_regime_id=flex["id"],
    )
    for index in range(1, 7):
        create_employee(client, company, name=f"Colaborador {index}")
    schedule = create_schedule(client, company)
    manual = add_manual_assignment(
        client,
        company,
        schedule,
        employee0["id"],
        start_at=datetime(2026, 1, 4, 8, tzinfo=UTC),
        end_at=datetime(2026, 1, 4, 17, tzinfo=UTC),
    )

    response = generate(
        client,
        company,
        schedule["id"],
        replace_existing=False,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["generated_count"] == 31
    assert body["day_off_count"] == 186 - 1
    assert len(body["schedule"]["assignments"]) == 31 + 185 + 1
    assert manual["id"] in {assignment["id"] for assignment in body["schedule"]["assignments"]}

    by_date = defaultdict(lambda: {"work": 0, "off": 0})
    for assignment in body["schedule"]["assignments"]:
        if assignment["employee_id"] != employee0["id"]:
            continue
        key = assignment["start_at"][:10]
        by_date[key]["off" if assignment["is_day_off"] else "work"] += 1
    assert by_date["2026-01-04"] == {"work": 1, "off": 0}
    assert all(not (counts["work"] and counts["off"]) for counts in by_date.values())
    assert all(validation["is_valid"] for validation in body["schedule"]["validation"])


def test_generate_replace_false_filters_night_work_day_off_with_timezone(
    client: TestClient,
) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    flex = create_work_regime(
        client,
        company,
        max_daily_hours="24.00",
        min_intershift_hours=0,
    )
    employee0 = create_employee(
        client,
        company,
        name="Colaborador 0",
        restrictions={"unavailable_weekdays": [0, 1]},
        work_regime_id=flex["id"],
    )
    for index in range(1, 7):
        create_employee(client, company, name=f"Colaborador {index}")
    schedule = create_schedule(client, company)
    manual = add_manual_assignment(
        client,
        company,
        schedule,
        employee0["id"],
        start_at=datetime(2026, 1, 4, 22, tzinfo=BRT),
        end_at=datetime(2026, 1, 5, 6, tzinfo=BRT),
    )

    response = generate(
        client,
        company,
        schedule["id"],
        replace_existing=False,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["generated_count"] == 31
    assert body["day_off_count"] == 186 - 2
    assert len(body["schedule"]["assignments"]) == 31 + 184 + 1
    assert manual["id"] in {assignment["id"] for assignment in body["schedule"]["assignments"]}
    assert all(validation["is_valid"] for validation in body["schedule"]["validation"])


def test_generate_validates_payload_and_active_employees(client: TestClient) -> None:
    company, schedule, _employees = setup_company_with_employees(client)

    invalid_timezone = generate(
        client,
        company,
        schedule["id"],
        timezone="Mars/Base",
    )
    assert invalid_timezone.status_code == 422

    invalid_template = generate(
        client,
        company,
        schedule["id"],
        templates=[template_payload(break_minutes=600)],
    )
    assert invalid_template.status_code == 422

    empty_employees = generate(
        client,
        company,
        schedule["id"],
        employee_ids=[],
    )
    assert empty_employees.status_code == 422

    empty_company = register_company(
        client, "Empresa Vazia", "33.444.555/0001-81", "admin@vazia.com"
    )
    empty_schedule = create_schedule(client, empty_company)
    create_employee(client, empty_company, name="Inativo", is_active=False)
    no_active = generate(client, empty_company, empty_schedule["id"])
    assert no_active.status_code == 422
    assert "No active employees" in no_active.json()["detail"]
