from datetime import UTC, datetime

from fastapi.testclient import TestClient

VALID_CPF = "52998224725"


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


def create_employee(client: TestClient, company: dict, **overrides) -> dict:
    payload = {"name": "Colaborador", "cpf": VALID_CPF, **overrides}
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


def get_regime(client: TestClient, company: dict, name: str = "5x2") -> dict:
    response = client.get("/api/v1/work-regimes", headers=auth_headers(company))
    assert response.status_code == 200, response.text
    return next(regime for regime in response.json() if regime["name"] == name)


def shift_payload(
    start_at: datetime,
    end_at: datetime,
    *,
    shift_id: str = "s1",
    break_minutes: int = 60,
) -> dict:
    return {
        "id": shift_id,
        "start_at": start_at.isoformat(),
        "end_at": end_at.isoformat(),
        "break_minutes": break_minutes,
    }


def test_validate_preview_returns_valid_result(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={
            "work_regime_id": regime["id"],
            "shifts": [
                shift_payload(
                    datetime(2026, 1, 5, 8, tzinfo=UTC),
                    datetime(2026, 1, 5, 17, tzinfo=UTC),
                )
            ],
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"is_valid": True, "violations": []}


def test_validate_preview_returns_rule_violation(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={
            "work_regime_id": regime["id"],
            "shifts": [
                shift_payload(
                    datetime(2026, 1, 5, 8, tzinfo=UTC),
                    datetime(2026, 1, 5, 19, tzinfo=UTC),
                )
            ],
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["is_valid"] is False
    assert len(body["violations"]) == 1
    violation = body["violations"][0]
    assert violation["code"] == "MAX_DAILY_HOURS"
    assert violation["severity"] == "ERROR"
    assert violation["legal_reference"] == "CF/88, Art. 7º, XIII"
    assert violation["shift_ids"] == ["s1"]
    assert violation["details"]["worked_minutes"] == 600
    assert violation["message"]


def test_validate_preview_rejects_regime_from_another_company(client: TestClient) -> None:
    company_a = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    company_b = register_company(client, "Empresa B", "22.333.444/0001-81", "admin@b.com")
    regime_a = get_regime(client, company_a)

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company_b),
        json={"work_regime_id": regime_a["id"], "shifts": []},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Work regime not found"


def test_validate_preview_rejects_employee_from_another_company(client: TestClient) -> None:
    company_a = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    company_b = register_company(client, "Empresa B", "22.333.444/0001-81", "admin@b.com")
    employee_a = create_employee(client, company_a)
    regime_b = get_regime(client, company_b)

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company_b),
        json={
            "work_regime_id": regime_b["id"],
            "employee_id": employee_a["id"],
            "shifts": [],
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Employee not found"


def test_validate_preview_requires_admin(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)
    create_employee_user(client, company, "func@a.com")
    employee_token = login(client, "func@a.com")

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={"work_regime_id": regime["id"], "shifts": []},
    )

    assert response.status_code == 403


def test_validate_preview_applies_employee_weekday_restriction(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)
    # Tarefa 3 usa 0=domingo; 2026-01-04 é domingo.
    employee = create_employee(
        client,
        company,
        restrictions={"unavailable_weekdays": [0]},
    )

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={
            "work_regime_id": regime["id"],
            "employee_id": employee["id"],
            "shifts": [
                shift_payload(
                    datetime(2026, 1, 4, 8, tzinfo=UTC),
                    datetime(2026, 1, 4, 17, tzinfo=UTC),
                )
            ],
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["is_valid"] is True
    assert len(body["violations"]) == 1
    violation = body["violations"][0]
    assert violation["code"] == "UNAVAILABLE_WEEKDAY"
    assert violation["severity"] == "WARNING"
    assert violation["details"]["weekday"] == 6


def test_validate_preview_rejects_single_long_night_shift(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={
            "work_regime_id": regime["id"],
            "shifts": [
                shift_payload(
                    datetime(2026, 1, 5, 20, tzinfo=UTC),
                    datetime(2026, 1, 6, 6, tzinfo=UTC),
                    shift_id="night-long",
                )
            ],
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["is_valid"] is False
    assert [violation["code"] for violation in body["violations"]] == ["MAX_DAILY_HOURS"]
    violation = body["violations"][0]
    assert violation["details"]["scope"] == "shift"
    assert violation["details"]["worked_minutes"] == 540
    assert violation["shift_ids"] == ["night-long"]


def test_validate_preview_splits_night_shift_hours_across_days(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={
            "work_regime_id": regime["id"],
            "shifts": [
                shift_payload(
                    datetime(2026, 1, 5, 22, tzinfo=UTC),
                    datetime(2026, 1, 6, 6, tzinfo=UTC),
                    shift_id="night-1",
                ),
                shift_payload(
                    datetime(2026, 1, 6, 18, tzinfo=UTC),
                    datetime(2026, 1, 7, 2, tzinfo=UTC),
                    shift_id="night-2",
                ),
            ],
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["is_valid"] is False
    assert [violation["code"] for violation in body["violations"]] == ["MAX_DAILY_HOURS"]
    violation = body["violations"][0]
    assert violation["details"]["scope"] == "day"
    assert violation["details"]["date"] == "2026-01-06"
    assert violation["details"]["worked_minutes"] == 630
    assert set(violation["shift_ids"]) == {"night-1", "night-2"}


def test_validate_preview_splits_night_shift_hours_across_iso_weeks(
    client: TestClient,
) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)
    updated = client.patch(
        f"/api/v1/work-regimes/{regime['id']}",
        headers=auth_headers(company),
        json={
            "work_days": 31,
            "max_daily_hours": "24.00",
            "max_weekly_hours": "35.00",
        },
    )
    assert updated.status_code == 200, updated.text

    shifts = [
        shift_payload(
            datetime(2026, 1, 4, 22, tzinfo=UTC),
            datetime(2026, 1, 5, 6, tzinfo=UTC),
            shift_id="sun",
        )
    ]
    shifts.extend(
        shift_payload(
            datetime(2026, 1, 5 + index, 18, tzinfo=UTC),
            datetime(2026, 1, 6 + index, 2, tzinfo=UTC),
            shift_id=f"d{index}",
        )
        for index in range(5)
    )

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={"work_regime_id": regime["id"], "shifts": shifts},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["is_valid"] is False
    assert [violation["code"] for violation in body["violations"]] == ["MAX_WEEKLY_HOURS"]
    violation = body["violations"][0]
    assert violation["details"]["iso_week"] == 2
    assert violation["details"]["worked_minutes"] == 2415


def test_validate_preview_checks_weekday_at_shift_end(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)
    # Tarefa 3 usa 1=segunda; o turno começa no domingo e termina na segunda.
    employee = create_employee(
        client,
        company,
        restrictions={"unavailable_weekdays": [1]},
    )

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={
            "work_regime_id": regime["id"],
            "employee_id": employee["id"],
            "shifts": [
                shift_payload(
                    datetime(2026, 1, 4, 22, tzinfo=UTC),
                    datetime(2026, 1, 5, 6, tzinfo=UTC),
                    shift_id="sun-night",
                )
            ],
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["is_valid"] is True
    assert [violation["code"] for violation in body["violations"]] == ["UNAVAILABLE_WEEKDAY"]
    violation = body["violations"][0]
    assert violation["severity"] == "WARNING"
    assert violation["details"]["weekday"] == 0
    assert violation["details"]["date"] == "2026-01-05"


def test_validate_preview_rejects_naive_datetime(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={
            "work_regime_id": regime["id"],
            "shifts": [
                {
                    "id": "s1",
                    "start_at": "2026-01-05T08:00:00",
                    "end_at": "2026-01-05T17:00:00",
                    "break_minutes": 60,
                }
            ],
        },
    )

    assert response.status_code == 422
    assert "timezone-aware" in response.text


def test_validate_preview_rejects_invalid_shift_interval(client: TestClient) -> None:
    company = register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")
    regime = get_regime(client, company)

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={
            "work_regime_id": regime["id"],
            "shifts": [
                {
                    "id": "s1",
                    "start_at": "2026-01-05T17:00:00+00:00",
                    "end_at": "2026-01-05T08:00:00+00:00",
                    "break_minutes": 0,
                }
            ],
        },
    )

    assert response.status_code == 422

    response = client.post(
        "/api/v1/schedules/validate-preview",
        headers=auth_headers(company),
        json={
            "work_regime_id": regime["id"],
            "shifts": [
                {
                    "id": "s1",
                    "start_at": "2026-01-05T08:00:00+00:00",
                    "end_at": "2026-01-05T09:00:00+00:00",
                    "break_minutes": 60,
                }
            ],
        },
    )

    assert response.status_code == 422
    assert "break_minutes must be less than the shift duration" in response.text
