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


def create_employee(
    client: TestClient,
    company: dict,
    *,
    name: str = "Colaborador",
    cpf: str = VALID_CPF,
    restrictions: dict | None = None,
) -> dict:
    payload = {"name": name, "cpf": cpf}
    if restrictions is not None:
        payload["restrictions"] = restrictions
    response = client.post(
        "/api/v1/employees",
        headers=auth_headers(company),
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_employee_user(client: TestClient, company: dict, email: str) -> None:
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


def login(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "senha-segura-123"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def create_schedule(
    client: TestClient,
    company: dict,
    *,
    year: int = 2026,
    month: int = 1,
    name: str = "Escala",
) -> dict:
    response = client.post(
        "/api/v1/schedules",
        headers=auth_headers(company),
        json={"year": year, "month": month, "name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def assignment_payload(
    employee_id: str,
    start_at: datetime,
    end_at: datetime,
    *,
    break_minutes: int = 60,
    force: bool = False,
    is_day_off: bool = False,
    notes: str | None = None,
) -> dict:
    return {
        "employee_id": employee_id,
        "start_at": start_at.isoformat(),
        "end_at": end_at.isoformat(),
        "break_minutes": break_minutes,
        "force": force,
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


def list_audit_logs(client: TestClient, company: dict, **params) -> list[dict]:
    response = client.get(
        "/api/v1/audit-logs",
        headers=auth_headers(company),
        params=params,
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_schedule_create_list_detail_and_duplicate(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")

    january = create_schedule(client, company, year=2026, month=1, name="Janeiro")
    assert january["status"] == "DRAFT"
    assert january["name"] == "Janeiro"

    duplicate = client.post(
        "/api/v1/schedules",
        headers=auth_headers(company),
        json={"year": 2026, "month": 1, "name": "Duplicada"},
    )
    assert duplicate.status_code == 409

    february = create_schedule(client, company, year=2026, month=2)
    listed = client.get("/api/v1/schedules", headers=auth_headers(company))
    assert listed.status_code == 200
    assert [item["month"] for item in listed.json()] == [2, 1]

    filtered = client.get(
        "/api/v1/schedules",
        headers=auth_headers(company),
        params={"year": 2026, "month": 1},
    )
    assert [item["id"] for item in filtered.json()] == [january["id"]]

    detail = client.get(
        f"/api/v1/schedules/{january['id']}",
        headers=auth_headers(company),
    )
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["id"] == january["id"]
    assert body["assignments"] == []
    assert body["validation"] == []
    assert body["status"] == "DRAFT"

    logs = list_audit_logs(client, company, entity_type="shift_schedule")
    assert {log["action"] for log in logs} == {"CREATE"}
    assert {log["entity_id"] for log in logs} == {january["id"], february["id"]}


def test_assignment_create_guardrail_blocks_error_with_legal_reference(
    client: TestClient,
) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    employee = create_employee(client, company)

    response = client.post(
        f"/api/v1/schedules/{schedule['id']}/assignments",
        headers=auth_headers(company),
        json=assignment_payload(
            employee["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 19, tzinfo=UTC),
        ),
    )

    assert response.status_code == 422, response.text
    body = response.json()
    assert body["message"]
    assert body["is_valid"] is False
    assert len(body["violations"]) == 1
    violation = body["violations"][0]
    assert violation["code"] == "MAX_DAILY_HOURS"
    assert violation["severity"] == "ERROR"
    assert violation["legal_reference"] == "CF/88, Art. 7º, XIII"
    assert violation["employee_id"] == employee["id"]

    detail = client.get(
        f"/api/v1/schedules/{schedule['id']}",
        headers=auth_headers(company),
    )
    assert detail.json()["assignments"] == []


def test_assignment_must_start_in_schedule_month(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company, year=2026, month=4)
    employee = create_employee(client, company)

    may_shift = client.post(
        f"/api/v1/schedules/{schedule['id']}/assignments",
        headers=auth_headers(company),
        json=assignment_payload(
            employee["id"],
            datetime(2026, 5, 4, 8, tzinfo=UTC),
            datetime(2026, 5, 4, 17, tzinfo=UTC),
        ),
    )
    assert may_shift.status_code == 422, may_shift.text
    assert "mês e ano da escala" in may_shift.json()["detail"]

    detail = client.get(
        f"/api/v1/schedules/{schedule['id']}",
        headers=auth_headers(company),
    )
    assert detail.json()["assignments"] == []

    crossing = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            employee["id"],
            datetime(2026, 4, 30, 23, tzinfo=UTC),
            datetime(2026, 5, 1, 7, tzinfo=UTC),
        ),
    )
    assert crossing["assignment"]["start_at"].startswith("2026-04-30T23:00:00")
    assert crossing["assignment"]["end_at"].startswith("2026-05-01T07:00:00")

    moved = client.patch(
        f"/api/v1/schedules/{schedule['id']}/assignments/{crossing['assignment']['id']}",
        headers=auth_headers(company),
        json={
            "start_at": datetime(2026, 5, 4, 8, tzinfo=UTC).isoformat(),
            "end_at": datetime(2026, 5, 4, 17, tzinfo=UTC).isoformat(),
        },
    )
    assert moved.status_code == 422, moved.text
    assert "mês e ano da escala" in moved.json()["detail"]


def test_warning_does_not_block_and_appears_in_validation(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    # 0=domingo na convenção da Tarefa 3.
    employee = create_employee(
        client,
        company,
        restrictions={"unavailable_weekdays": [0]},
    )

    created = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            employee["id"],
            datetime(2026, 1, 4, 8, tzinfo=UTC),
            datetime(2026, 1, 4, 17, tzinfo=UTC),
        ),
    )

    assert created["forced"] is False
    assert len(created["validation"]) == 1
    validation = created["validation"][0]
    assert validation["is_valid"] is True
    assert validation["employee_id"] == employee["id"]
    assert [item["code"] for item in validation["violations"]] == ["UNAVAILABLE_WEEKDAY"]
    assert validation["violations"][0]["severity"] == "WARNING"

    detail = client.get(
        f"/api/v1/schedules/{schedule['id']}",
        headers=auth_headers(company),
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["validation"][0]["violations"][0]["code"] == "UNAVAILABLE_WEEKDAY"

    published = client.post(
        f"/api/v1/schedules/{schedule['id']}/publish",
        headers=auth_headers(company),
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "PUBLISHED"
    assert published.json()["published_at"] is not None


def test_force_in_draft_records_audit_and_publish_blocks(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    employee = create_employee(client, company)

    created = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            employee["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 19, tzinfo=UTC),
            force=True,
        ),
    )
    assert created["forced"] is True
    assert created["validation"][0]["is_valid"] is False

    detail = client.get(
        f"/api/v1/schedules/{schedule['id']}",
        headers=auth_headers(company),
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["validation"][0]["is_valid"] is False
    assert detail.json()["validation"][0]["violations"][0]["code"] == "MAX_DAILY_HOURS"

    logs = list_audit_logs(client, company, entity_type="shift_assignment")
    create_log = next(log for log in logs if log["action"] == "CREATE")
    assert create_log["after_data"]["forced"] is True
    assert create_log["after_data"]["violations"][0]["code"] == "MAX_DAILY_HOURS"

    publish_blocked = client.post(
        f"/api/v1/schedules/{schedule['id']}/publish",
        headers=auth_headers(company),
    )
    assert publish_blocked.status_code == 422, publish_blocked.text
    blocked_body = publish_blocked.json()
    assert blocked_body["is_valid"] is False
    assert blocked_body["violations"][0]["code"] == "MAX_DAILY_HOURS"

    fixed = client.patch(
        f"/api/v1/schedules/{schedule['id']}/assignments/{created['assignment']['id']}",
        headers=auth_headers(company),
        json={
            "end_at": datetime(2026, 1, 5, 17, tzinfo=UTC).isoformat(),
        },
    )
    assert fixed.status_code == 200, fixed.text
    assert fixed.json()["validation"][0]["is_valid"] is True

    published = client.post(
        f"/api/v1/schedules/{schedule['id']}/publish",
        headers=auth_headers(company),
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "PUBLISHED"

    actions = [log["action"] for log in list_audit_logs(client, company)]
    assert "CREATE" in actions
    assert "UPDATE" in actions
    assert "PUBLISH" in actions


def test_patch_guardrail_blocks_and_force_records_error(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    employee = create_employee(client, company)
    created = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            employee["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
        ),
    )
    assignment_id = created["assignment"]["id"]

    blocked = client.patch(
        f"/api/v1/schedules/{schedule['id']}/assignments/{assignment_id}",
        headers=auth_headers(company),
        json={"end_at": datetime(2026, 1, 5, 19, tzinfo=UTC).isoformat()},
    )
    assert blocked.status_code == 422, blocked.text
    assert blocked.json()["violations"][0]["code"] == "MAX_DAILY_HOURS"

    detail = client.get(
        f"/api/v1/schedules/{schedule['id']}",
        headers=auth_headers(company),
    )
    assert detail.json()["assignments"][0]["end_at"].startswith("2026-01-05T17:00:00")

    forced = client.patch(
        f"/api/v1/schedules/{schedule['id']}/assignments/{assignment_id}",
        headers=auth_headers(company),
        json={
            "end_at": datetime(2026, 1, 5, 19, tzinfo=UTC).isoformat(),
            "force": True,
        },
    )
    assert forced.status_code == 200, forced.text
    assert forced.json()["forced"] is True
    assert forced.json()["validation"][0]["is_valid"] is False

    logs = list_audit_logs(
        client,
        company,
        entity_type="shift_assignment",
        entity_id=assignment_id,
    )
    update_log = next(log for log in logs if log["action"] == "UPDATE")
    assert update_log["after_data"]["forced"] is True
    assert update_log["after_data"]["violations"][0]["code"] == "MAX_DAILY_HOURS"

    publish_blocked = client.post(
        f"/api/v1/schedules/{schedule['id']}/publish",
        headers=auth_headers(company),
    )
    assert publish_blocked.status_code == 422


def test_update_assignment_swap_employee_revalidates_both(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    first = create_employee(client, company, name="Primeiro", cpf=VALID_CPF)
    second = create_employee(client, company, name="Segundo", cpf=SECOND_CPF)

    created = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            first["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
        ),
    )
    assignment_id = created["assignment"]["id"]

    response = client.patch(
        f"/api/v1/schedules/{schedule['id']}/assignments/{assignment_id}",
        headers=auth_headers(company),
        json={"employee_id": second["id"]},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["assignment"]["employee_id"] == second["id"]
    assert {item["employee_id"] for item in body["validation"]} == {
        first["id"],
        second["id"],
    }
    assert all(item["is_valid"] for item in body["validation"])

    logs = list_audit_logs(
        client,
        company,
        entity_type="shift_assignment",
        entity_id=assignment_id,
    )
    update_log = next(log for log in logs if log["action"] == "UPDATE")
    assert update_log["before_data"]["employee_id"] == first["id"]
    assert update_log["after_data"]["employee_id"] == second["id"]


def test_delete_assignment_audits_before_data(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    employee = create_employee(client, company)
    created = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            employee["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
        ),
    )
    assignment_id = created["assignment"]["id"]

    deleted = client.delete(
        f"/api/v1/schedules/{schedule['id']}/assignments/{assignment_id}",
        headers=auth_headers(company),
    )
    assert deleted.status_code == 204

    detail = client.get(
        f"/api/v1/schedules/{schedule['id']}",
        headers=auth_headers(company),
    )
    assert detail.json()["assignments"] == []

    logs = list_audit_logs(
        client,
        company,
        entity_type="shift_assignment",
        entity_id=assignment_id,
    )
    delete_log = next(log for log in logs if log["action"] == "DELETE")
    assert delete_log["before_data"]["id"] == assignment_id
    assert delete_log["after_data"] is None


def test_multi_tenant_isolation(client: TestClient) -> None:
    company_a = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    company_b = register_company(client, "Empresa B", "22.333.444/0001-81", "admin@b.com")
    schedule_a = create_schedule(client, company_a)
    employee_a = create_employee(client, company_a)
    employee_b = create_employee(client, company_b)
    created = add_assignment(
        client,
        company_a,
        schedule_a["id"],
        assignment_payload(
            employee_a["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
        ),
    )
    assignment_id = created["assignment"]["id"]

    assert (
        client.get(
            f"/api/v1/schedules/{schedule_a['id']}",
            headers=auth_headers(company_b),
        ).status_code
        == 404
    )
    assert client.get("/api/v1/schedules", headers=auth_headers(company_b)).json() == []
    assert (
        client.post(
            f"/api/v1/schedules/{schedule_a['id']}/publish",
            headers=auth_headers(company_b),
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/schedules/{schedule_a['id']}/assignments/{assignment_id}",
            headers=auth_headers(company_b),
            json={"notes": "tentativa"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/schedules/{schedule_a['id']}/assignments/{assignment_id}",
            headers=auth_headers(company_b),
        ).status_code
        == 404
    )

    cross_employee = client.post(
        f"/api/v1/schedules/{schedule_a['id']}/assignments",
        headers=auth_headers(company_a),
        json=assignment_payload(
            employee_b["id"],
            datetime(2026, 1, 6, 8, tzinfo=UTC),
            datetime(2026, 1, 6, 17, tzinfo=UTC),
        ),
    )
    assert cross_employee.status_code == 404

    logs_b = list_audit_logs(client, company_b)
    assert logs_b == []


def test_rbac_blocks_employee_on_all_new_routes(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    employee = create_employee(client, company)
    created = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            employee["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
        ),
    )
    assignment_id = created["assignment"]["id"]

    create_employee_user(client, company, "func@a.com")
    token = login(client, "func@a.com")
    headers = {"Authorization": f"Bearer {token}"}

    requests = [
        ("get", "/api/v1/schedules", None),
        ("post", "/api/v1/schedules", {"year": 2026, "month": 3}),
        ("get", f"/api/v1/schedules/{schedule['id']}", None),
        ("post", f"/api/v1/schedules/{schedule['id']}/publish", None),
        (
            "post",
            f"/api/v1/schedules/{schedule['id']}/assignments",
            assignment_payload(
                employee["id"],
                datetime(2026, 1, 6, 8, tzinfo=UTC),
                datetime(2026, 1, 6, 17, tzinfo=UTC),
            ),
        ),
        (
            "patch",
            f"/api/v1/schedules/{schedule['id']}/assignments/{assignment_id}",
            {"notes": "tentativa"},
        ),
        (
            "delete",
            f"/api/v1/schedules/{schedule['id']}/assignments/{assignment_id}",
            None,
        ),
        ("get", "/api/v1/audit-logs", None),
    ]

    for method, path, payload in requests:
        response = client.request(method, path, headers=headers, json=payload)
        assert response.status_code == 403, (method, path, response.text)


def test_audit_logs_filter_order_and_no_cpf(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    employee = create_employee(client, company)
    created = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            employee["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
        ),
    )
    assignment_id = created["assignment"]["id"]

    logs = list_audit_logs(client, company)
    assert len(logs) == 2
    assert logs[0]["entity_type"] == "shift_assignment"
    assert logs[0]["action"] == "CREATE"
    assert logs[0]["actor_user_id"] is not None
    assert logs[1]["entity_type"] == "shift_schedule"
    assert logs[1]["before_data"] is None
    assert logs[1]["after_data"]["status"] == "DRAFT"

    filtered = list_audit_logs(
        client,
        company,
        entity_type="shift_assignment",
        entity_id=assignment_id,
    )
    assert len(filtered) == 1
    assert filtered[0]["entity_id"] == assignment_id

    limited = list_audit_logs(client, company, limit=50)
    assert len(limited) == 2

    too_small = client.get(
        "/api/v1/audit-logs",
        headers=auth_headers(company),
        params={"limit": 49},
    )
    assert too_small.status_code == 422

    too_large = client.get(
        "/api/v1/audit-logs",
        headers=auth_headers(company),
        params={"limit": 201},
    )
    assert too_large.status_code == 422

    maximum = client.get(
        "/api/v1/audit-logs",
        headers=auth_headers(company),
        params={"limit": 200},
    )
    assert maximum.status_code == 200

    raw = client.get("/api/v1/audit-logs", headers=auth_headers(company)).text
    assert VALID_CPF not in raw
    assert "***.***.***-25" not in raw


def test_force_is_rejected_on_published_schedule(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    schedule = create_schedule(client, company)
    employee = create_employee(client, company)
    created = add_assignment(
        client,
        company,
        schedule["id"],
        assignment_payload(
            employee["id"],
            datetime(2026, 1, 5, 8, tzinfo=UTC),
            datetime(2026, 1, 5, 17, tzinfo=UTC),
        ),
    )
    published = client.post(
        f"/api/v1/schedules/{schedule['id']}/publish",
        headers=auth_headers(company),
    )
    assert published.status_code == 200, published.text

    forced_create = client.post(
        f"/api/v1/schedules/{schedule['id']}/assignments",
        headers=auth_headers(company),
        json=assignment_payload(
            employee["id"],
            datetime(2026, 1, 6, 8, tzinfo=UTC),
            datetime(2026, 1, 6, 19, tzinfo=UTC),
            force=True,
        ),
    )
    assert forced_create.status_code == 422
    assert "publicada" in forced_create.json()["detail"]

    forced_update = client.patch(
        f"/api/v1/schedules/{schedule['id']}/assignments/{created['assignment']['id']}",
        headers=auth_headers(company),
        json={"force": True, "notes": "tentativa"},
    )
    assert forced_update.status_code == 422
    assert "publicada" in forced_update.json()["detail"]
