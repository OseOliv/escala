from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee, WorkRegime

VALID_CPF = "529.982.247-25"
VALID_CPF_DIGITS = "52998224725"


def register_company(
    client: TestClient,
    name: str,
    cnpj: str,
    email: str,
) -> dict:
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


def create_user(client: TestClient, company: dict, email: str) -> dict:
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


def create_named_resource(
    client: TestClient,
    company: dict,
    path: str,
    name: str,
) -> dict:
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
    **overrides,
):
    payload = {"name": "Colaborador", **overrides}
    return client.post(
        "/api/v1/employees",
        headers=auth_headers(company),
        json=payload,
    )


@pytest.fixture()
def company_a(client: TestClient) -> dict:
    return register_company(client, "Empresa A", "11.222.333/0001-81", "admin@a.com")


@pytest.fixture()
def company_b(client: TestClient) -> dict:
    return register_company(client, "Empresa B", "22.333.444/0001-81", "admin@b.com")


# ---------------------------------------------------------------------------
# Seed de regimes e catálogos
# ---------------------------------------------------------------------------


def test_register_company_seeds_default_work_regimes(client: TestClient, company_a: dict) -> None:
    response = client.get("/api/v1/work-regimes", headers=auth_headers(company_a))

    assert response.status_code == 200
    regimes = {regime["name"]: regime for regime in response.json()}
    assert set(regimes) == {"5x2", "6x1", "12x36"}

    assert regimes["5x2"]["work_days"] == 5
    assert regimes["5x2"]["off_days"] == 2
    assert regimes["5x2"]["max_daily_hours"] == "8.00"
    assert regimes["5x2"]["max_weekly_hours"] == "40.00"

    assert regimes["6x1"]["max_weekly_hours"] == "44.00"

    assert regimes["12x36"]["work_days"] == 1
    assert regimes["12x36"]["off_days"] == 1
    assert regimes["12x36"]["max_daily_hours"] == "12.00"
    assert regimes["12x36"]["max_weekly_hours"] == "48.00"
    assert regimes["12x36"]["min_intershift_hours"] == 36

    for regime in regimes.values():
        assert regime["is_active"] is True
        assert regime["legal_source_url"].startswith("https://www.planalto.gov.br/")


def test_department_crud(client: TestClient, company_a: dict) -> None:
    headers = auth_headers(company_a)

    created = client.post("/api/v1/departments", headers=headers, json={"name": "  Operações  "})
    assert created.status_code == 201, created.text
    department = created.json()
    assert department["name"] == "Operações"
    assert department["company_id"] == company_a["company"]["id"]

    duplicate = client.post("/api/v1/departments", headers=headers, json={"name": "Operações"})
    assert duplicate.status_code == 409

    listed = client.get("/api/v1/departments", headers=headers)
    assert [item["name"] for item in listed.json()] == ["Operações"]

    updated = client.patch(
        f"/api/v1/departments/{department['id']}",
        headers=headers,
        json={"name": "Operações Noturnas"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Operações Noturnas"

    blank = client.post("/api/v1/departments", headers=headers, json={"name": "   "})
    assert blank.status_code == 422

    deleted = client.delete(f"/api/v1/departments/{department['id']}", headers=headers)
    assert deleted.status_code == 204
    assert client.get("/api/v1/departments", headers=headers).json() == []


def test_job_role_crud(client: TestClient, company_a: dict) -> None:
    headers = auth_headers(company_a)

    created = client.post("/api/v1/job-roles", headers=headers, json={"name": "Atendente"})
    assert created.status_code == 201, created.text
    job_role = created.json()

    duplicate = client.post("/api/v1/job-roles", headers=headers, json={"name": "Atendente"})
    assert duplicate.status_code == 409

    updated = client.patch(
        f"/api/v1/job-roles/{job_role['id']}",
        headers=headers,
        json={"name": "Atendente Sênior"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Atendente Sênior"

    listed = client.get("/api/v1/job-roles", headers=headers)
    assert [item["name"] for item in listed.json()] == ["Atendente Sênior"]

    deleted = client.delete(f"/api/v1/job-roles/{job_role['id']}", headers=headers)
    assert deleted.status_code == 204
    assert client.get("/api/v1/job-roles", headers=headers).json() == []


def test_work_regime_crud_and_deactivation(client: TestClient, company_a: dict) -> None:
    headers = auth_headers(company_a)

    created = client.post(
        "/api/v1/work-regimes",
        headers=headers,
        json={
            "name": "4x3",
            "work_days": 4,
            "off_days": 3,
            "max_daily_hours": "8.00",
            "max_weekly_hours": "32.00",
            "min_intershift_hours": 12,
        },
    )
    assert created.status_code == 201, created.text
    regime = created.json()
    assert regime["min_intrajornada_minutes_over_6h"] == 60
    assert regime["min_intrajornada_minutes_4h_to_6h"] == 15
    assert regime["min_dsr_hours"] == 24
    assert regime["is_active"] is True

    duplicate = client.post(
        "/api/v1/work-regimes",
        headers=headers,
        json={
            "name": "4x3",
            "work_days": 4,
            "off_days": 3,
            "max_daily_hours": "8.00",
            "max_weekly_hours": "32.00",
        },
    )
    assert duplicate.status_code == 409

    updated = client.patch(
        f"/api/v1/work-regimes/{regime['id']}",
        headers=headers,
        json={"is_active": False, "max_weekly_hours": "30.00"},
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False
    assert updated.json()["max_weekly_hours"] == "30.00"

    invalid = client.post(
        "/api/v1/work-regimes",
        headers=headers,
        json={
            "name": "Inválido",
            "work_days": 0,
            "off_days": 2,
            "max_daily_hours": "8.00",
            "max_weekly_hours": "40.00",
        },
    )
    assert invalid.status_code == 422


@pytest.mark.parametrize(
    "unsafe_url",
    [
        "javascript:alert(document.cookie)",
        "JavaScript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "ftp://example.com/arquivo",
        "//evil.example.com",
        "https://exa mple.com",
        "https://example.com\\@evil.com",
    ],
)
def test_work_regime_rejects_unsafe_legal_source_url(
    client: TestClient, company_a: dict, unsafe_url: str
) -> None:
    headers = auth_headers(company_a)
    payload = {
        "name": "Regime suspeito",
        "work_days": 5,
        "off_days": 2,
        "max_daily_hours": "8.00",
        "max_weekly_hours": "40.00",
        "legal_source_url": unsafe_url,
    }

    created = client.post("/api/v1/work-regimes", headers=headers, json=payload)
    assert created.status_code == 422, created.text
    assert unsafe_url not in created.text

    regime = client.get("/api/v1/work-regimes", headers=headers).json()[0]
    updated = client.patch(
        f"/api/v1/work-regimes/{regime['id']}",
        headers=headers,
        json={"legal_source_url": unsafe_url},
    )
    assert updated.status_code == 422, updated.text
    assert unsafe_url not in updated.text


def test_work_regime_accepts_http_and_https_legal_source_url(
    client: TestClient, company_a: dict
) -> None:
    headers = auth_headers(company_a)
    payload = {
        "name": "Regime com fonte",
        "work_days": 5,
        "off_days": 2,
        "max_daily_hours": "8.00",
        "max_weekly_hours": "40.00",
        "legal_source_url": "https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452.htm",
    }

    created = client.post("/api/v1/work-regimes", headers=headers, json=payload)
    assert created.status_code == 201, created.text
    regime = created.json()
    assert regime["legal_source_url"] == payload["legal_source_url"]

    updated = client.patch(
        f"/api/v1/work-regimes/{regime['id']}",
        headers=headers,
        json={"legal_source_url": "http://example.com/lei"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["legal_source_url"] == "http://example.com/lei"


def test_work_regime_read_sanitizes_unsafe_legacy_url(
    client: TestClient, db_session: Session, company_a: dict
) -> None:
    db_session.add(
        WorkRegime(
            company_id=UUID(company_a["company"]["id"]),
            name="Regime legado",
            work_days=5,
            off_days=2,
            max_daily_hours=Decimal("8.00"),
            max_weekly_hours=Decimal("40.00"),
            legal_source_url="javascript:alert(document.cookie)",
        )
    )
    db_session.commit()

    response = client.get("/api/v1/work-regimes", headers=auth_headers(company_a))

    assert response.status_code == 200
    legacy = next(item for item in response.json() if item["name"] == "Regime legado")
    assert legacy["legal_source_url"] is None


# ---------------------------------------------------------------------------
# Colaboradores, CPF e LGPD
# ---------------------------------------------------------------------------


def test_employee_crud_masks_cpf(client: TestClient, db_session: Session, company_a: dict) -> None:
    headers = auth_headers(company_a)
    department = create_named_resource(client, company_a, "departments", "Operações")
    job_role = create_named_resource(client, company_a, "job-roles", "Atendente")
    regimes = client.get("/api/v1/work-regimes", headers=headers).json()
    regime_5x2 = next(item for item in regimes if item["name"] == "5x2")

    created = create_employee(
        client,
        company_a,
        name="Maria Silva",
        registration_code="MAT-001",
        cpf=VALID_CPF,
        department_id=department["id"],
        job_role_id=job_role["id"],
        work_regime_id=regime_5x2["id"],
        restrictions={
            "preferred_shift": "Manhã",
            "unavailable_weekdays": [6, 0, 6],
            "notes": "Prefere trabalhar aos sábados.",
        },
    )
    assert created.status_code == 201, created.text
    employee = created.json()

    assert employee["cpf_masked"] == "***.***.***-25"
    assert "cpf" not in employee
    assert employee["restrictions"] == {
        "preferred_shift": "Manhã",
        "unavailable_weekdays": [0, 6],
        "notes": "Prefere trabalhar aos sábados.",
    }
    assert employee["contract_type"] == "CLT"
    assert employee["department_id"] == department["id"]
    assert employee["job_role_id"] == job_role["id"]
    assert employee["work_regime_id"] == regime_5x2["id"]

    stored = db_session.scalar(select(Employee).where(Employee.id == UUID(employee["id"])))
    assert stored is not None
    assert stored.cpf == VALID_CPF_DIGITS

    listed = client.get("/api/v1/employees", headers=headers)
    assert listed.status_code == 200
    assert listed.json()[0]["cpf_masked"] == "***.***.***-25"
    assert "cpf" not in listed.json()[0]

    updated = client.patch(
        f"/api/v1/employees/{employee['id']}",
        headers=headers,
        json={"name": "Maria Souza", "is_active": False, "restrictions": None},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Maria Souza"
    assert updated.json()["is_active"] is False
    assert updated.json()["restrictions"] == {
        "preferred_shift": None,
        "unavailable_weekdays": [],
        "notes": None,
    }

    deleted = client.delete(f"/api/v1/employees/{employee['id']}", headers=headers)
    assert deleted.status_code == 204
    assert client.get("/api/v1/employees", headers=headers).json() == []


@pytest.mark.parametrize(
    "cpf",
    [
        "123",
        "111.111.111-11",
        "529.982.247-24",
    ],
)
def test_invalid_cpf_is_rejected_without_echoing_value(
    client: TestClient, company_a: dict, cpf: str
) -> None:
    response = create_employee(client, company_a, name="CPF Inválido", cpf=cpf)

    assert response.status_code == 422
    assert cpf not in response.text
    assert cpf.replace(".", "").replace("-", "") not in response.text
    detail = response.json()["detail"][0]
    assert detail["loc"] == ["body", "cpf"]
    assert "input" not in detail


def test_duplicate_cpf_is_rejected_per_company(
    client: TestClient, company_a: dict, company_b: dict
) -> None:
    first = create_employee(client, company_a, name="Pessoa A", cpf=VALID_CPF)
    assert first.status_code == 201, first.text

    duplicate = create_employee(client, company_a, name="Pessoa A2", cpf=VALID_CPF)
    assert duplicate.status_code == 409

    other_company = create_employee(client, company_b, name="Pessoa B", cpf=VALID_CPF)
    assert other_company.status_code == 201, other_company.text


def test_employee_rejects_blank_name(client: TestClient, company_a: dict) -> None:
    response = create_employee(client, company_a, name="   ")

    assert response.status_code == 422


def test_employee_rejects_invalid_weekday(client: TestClient, company_a: dict) -> None:
    response = create_employee(
        client,
        company_a,
        restrictions={"unavailable_weekdays": [7]},
    )

    assert response.status_code == 422


def test_employee_accepts_empty_cpf(client: TestClient, company_a: dict) -> None:
    response = create_employee(client, company_a, name="Sem CPF", cpf="")

    assert response.status_code == 201, response.text
    assert response.json()["cpf_masked"] is None


def test_delete_department_and_job_role_clear_employee_references(
    client: TestClient, company_a: dict
) -> None:
    headers = auth_headers(company_a)
    department = create_named_resource(client, company_a, "departments", "Operações")
    job_role = create_named_resource(client, company_a, "job-roles", "Atendente")
    employee = create_employee(
        client,
        company_a,
        department_id=department["id"],
        job_role_id=job_role["id"],
    ).json()

    assert (
        client.delete(f"/api/v1/departments/{department['id']}", headers=headers).status_code == 204
    )
    assert client.delete(f"/api/v1/job-roles/{job_role['id']}", headers=headers).status_code == 204

    updated = client.get("/api/v1/employees", headers=headers).json()[0]
    assert updated["id"] == employee["id"]
    assert updated["department_id"] is None
    assert updated["job_role_id"] is None


# ---------------------------------------------------------------------------
# Isolamento multi-tenant
# ---------------------------------------------------------------------------


def test_department_isolation_between_companies(
    client: TestClient, company_a: dict, company_b: dict
) -> None:
    department_a = create_named_resource(client, company_a, "departments", "A")
    department_b = create_named_resource(client, company_b, "departments", "B")

    assert [
        item["id"]
        for item in client.get("/api/v1/departments", headers=auth_headers(company_a)).json()
    ] == [department_a["id"]]

    cross_patch = client.patch(
        f"/api/v1/departments/{department_b['id']}",
        headers=auth_headers(company_a),
        json={"name": "Invadido"},
    )
    assert cross_patch.status_code == 404

    cross_delete = client.delete(
        f"/api/v1/departments/{department_b['id']}", headers=auth_headers(company_a)
    )
    assert cross_delete.status_code == 404


def test_job_role_isolation_between_companies(
    client: TestClient, company_a: dict, company_b: dict
) -> None:
    job_role_a = create_named_resource(client, company_a, "job-roles", "A")
    job_role_b = create_named_resource(client, company_b, "job-roles", "B")

    listed = client.get("/api/v1/job-roles", headers=auth_headers(company_a)).json()
    assert [item["id"] for item in listed] == [job_role_a["id"]]

    cross_patch = client.patch(
        f"/api/v1/job-roles/{job_role_b['id']}",
        headers=auth_headers(company_a),
        json={"name": "Invadido"},
    )
    assert cross_patch.status_code == 404

    cross_delete = client.delete(
        f"/api/v1/job-roles/{job_role_b['id']}", headers=auth_headers(company_a)
    )
    assert cross_delete.status_code == 404


def test_work_regime_isolation_between_companies(
    client: TestClient, company_a: dict, company_b: dict
) -> None:
    regimes_b = client.get("/api/v1/work-regimes", headers=auth_headers(company_b)).json()
    regime_b = regimes_b[0]

    listed = client.get("/api/v1/work-regimes", headers=auth_headers(company_a)).json()
    assert all(item["company_id"] == company_a["company"]["id"] for item in listed)
    assert regime_b["id"] not in {item["id"] for item in listed}

    cross_patch = client.patch(
        f"/api/v1/work-regimes/{regime_b['id']}",
        headers=auth_headers(company_a),
        json={"is_active": False},
    )
    assert cross_patch.status_code == 404


def test_employee_isolation_between_companies(
    client: TestClient, company_a: dict, company_b: dict
) -> None:
    employee_a = create_employee(client, company_a, name="Pessoa A").json()

    assert client.get("/api/v1/employees", headers=auth_headers(company_b)).json() == []

    cross_patch = client.patch(
        f"/api/v1/employees/{employee_a['id']}",
        headers=auth_headers(company_b),
        json={"name": "Invadido"},
    )
    assert cross_patch.status_code == 404

    cross_delete = client.delete(
        f"/api/v1/employees/{employee_a['id']}", headers=auth_headers(company_b)
    )
    assert cross_delete.status_code == 404


def test_employee_rejects_cross_tenant_references(
    client: TestClient, company_a: dict, company_b: dict
) -> None:
    department_b = create_named_resource(client, company_b, "departments", "B")
    job_role_b = create_named_resource(client, company_b, "job-roles", "B")
    regime_b = client.get("/api/v1/work-regimes", headers=auth_headers(company_b)).json()[0]
    user_b = create_user(client, company_b, "func-b@b.com")

    for field, value in (
        ("department_id", department_b["id"]),
        ("job_role_id", job_role_b["id"]),
        ("work_regime_id", regime_b["id"]),
        ("user_id", user_b["id"]),
    ):
        response = create_employee(client, company_a, **{field: value})
        assert response.status_code == 404, (field, response.text)


def test_employee_user_link_is_unique_and_company_scoped(
    client: TestClient, company_a: dict, company_b: dict
) -> None:
    user_a = create_user(client, company_a, "func-a@a.com")
    user_b = create_user(client, company_b, "func-b@b.com")

    first = create_employee(client, company_a, name="Pessoa A", user_id=user_a["id"])
    assert first.status_code == 201, first.text

    duplicate = create_employee(client, company_a, name="Pessoa A2", user_id=user_a["id"])
    assert duplicate.status_code == 409

    cross_tenant = create_employee(client, company_a, name="Pessoa B", user_id=user_b["id"])
    assert cross_tenant.status_code == 404

    unlinked = client.patch(
        f"/api/v1/employees/{first.json()['id']}",
        headers=auth_headers(company_a),
        json={"user_id": None},
    )
    assert unlinked.status_code == 200
    assert unlinked.json()["user_id"] is None


# ---------------------------------------------------------------------------
# RBAC e fontes legais
# ---------------------------------------------------------------------------


def test_employee_cannot_access_admin_endpoints(client: TestClient, company_a: dict) -> None:
    create_user(client, company_a, "func-rbac@a.com")
    employee_token = login(client, "func-rbac@a.com")
    headers = {"Authorization": f"Bearer {employee_token}"}

    for method, path in (
        ("get", "/api/v1/departments"),
        ("post", "/api/v1/departments"),
        ("get", "/api/v1/job-roles"),
        ("post", "/api/v1/job-roles"),
        ("get", "/api/v1/work-regimes"),
        ("post", "/api/v1/work-regimes"),
        ("get", "/api/v1/employees"),
        ("post", "/api/v1/employees"),
    ):
        response = getattr(client, method)(
            path,
            headers=headers,
            **({"json": {"name": "X"}} if method == "post" else {}),
        )
        assert response.status_code == 403, (method, path, response.text)


def test_employee_can_read_legal_references(client: TestClient, company_a: dict) -> None:
    create_user(client, company_a, "func-legal@a.com")
    employee_token = login(client, "func-legal@a.com")

    response = client.get(
        "/api/v1/legal-references",
        headers={"Authorization": f"Bearer {employee_token}"},
    )

    assert response.status_code == 200


def test_legal_references_require_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/legal-references")

    assert response.status_code == 401


def test_legal_references_are_curated_and_official(client: TestClient, company_a: dict) -> None:
    response = client.get("/api/v1/legal-references", headers=auth_headers(company_a))

    assert response.status_code == 200
    references = response.json()
    ids = {item["id"] for item in references}
    assert {
        "cf-88-art-7-xiii",
        "cf-88-art-7-xv",
        "clt-art-66",
        "clt-art-67",
        "clt-art-71",
        "clt-art-59-a",
        "mte-jornada",
        "escala-5x2-cct",
    } <= ids

    for item in references:
        assert item["title"]
        assert item["article"]
        assert item["summary"]
        assert item["url"].startswith(("https://www.planalto.gov.br/", "https://www.gov.br/"))
