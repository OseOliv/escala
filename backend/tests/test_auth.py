from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import User

REGISTER_PAYLOAD = {
    "company_name": "Empresa A",
    "cnpj": "11.222.333/0001-81",
    "admin_name": "Admin A",
    "admin_email": "admin@empresa-a.com",
    "password": "senha-segura-123",
}


def register_company(client: TestClient, **overrides) -> dict:
    payload = {**REGISTER_PAYLOAD, **overrides}
    response = client.post("/api/v1/auth/register-company", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_user(
    client: TestClient, token: str, *, name: str, email: str, role: str = "EMPLOYEE"
) -> dict:
    response = client.post(
        "/api/v1/users",
        headers=auth_headers(token),
        json={"name": name, "email": email, "password": "senha-segura-123", "role": role},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_register_company_returns_token_and_company(client: TestClient) -> None:
    body = register_company(client)

    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "admin@empresa-a.com"
    assert body["user"]["role"] == "ADMIN"
    assert body["user"]["is_active"] is True
    assert "password_hash" not in body["user"]
    assert body["company"]["name"] == "Empresa A"
    assert body["company"]["cnpj"] == "11222333000181"
    assert body["company"]["default_work_regime"] == "5x2"


def test_register_company_short_password_does_not_echo_value(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register-company",
        json={**REGISTER_PAYLOAD, "password": "abc"},
    )

    assert response.status_code == 422
    assert "abc" not in response.text
    detail = response.json()["detail"][0]
    assert detail["loc"] == ["body", "password"]
    assert "input" not in detail


def test_register_company_rejects_blank_names(client: TestClient) -> None:
    for field in ("company_name", "admin_name"):
        response = client.post(
            "/api/v1/auth/register-company",
            json={**REGISTER_PAYLOAD, field: "   "},
        )
        assert response.status_code == 422, field


@pytest.mark.parametrize(
    "cnpj",
    [
        "abc",
        "123",
        "11.222.333/0001-82",
        "11.111.111/1111-11",
    ],
)
def test_register_company_rejects_invalid_cnpj(client: TestClient, cnpj: str) -> None:
    response = client.post(
        "/api/v1/auth/register-company",
        json={**REGISTER_PAYLOAD, "cnpj": cnpj},
    )

    assert response.status_code == 422


def test_register_company_accepts_empty_cnpj(client: TestClient) -> None:
    body = register_company(client, cnpj="")

    assert body["company"]["cnpj"] is None


def test_register_company_normalizes_email_to_lowercase(client: TestClient) -> None:
    body = register_company(client, admin_email="Admin@Empresa-A.com")

    assert body["user"]["email"] == "admin@empresa-a.com"

    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@empresa-a.com", "password": "senha-segura-123"},
    )
    assert login_response.status_code == 200


def test_register_company_duplicate_email_returns_409(client: TestClient) -> None:
    register_company(client)

    response = client.post(
        "/api/v1/auth/register-company",
        json={**REGISTER_PAYLOAD, "cnpj": "22.333.444/0001-81"},
    )

    assert response.status_code == 409


def test_register_company_duplicate_cnpj_returns_409(client: TestClient) -> None:
    register_company(client)

    response = client.post(
        "/api/v1/auth/register-company",
        json={**REGISTER_PAYLOAD, "admin_email": "outro@empresa-b.com"},
    )

    assert response.status_code == 409


def test_create_user_short_password_does_not_echo_value(client: TestClient) -> None:
    admin = register_company(client)

    response = client.post(
        "/api/v1/users",
        headers=auth_headers(admin["access_token"]),
        json={
            "name": "Funcionario",
            "email": "func@empresa-a.com",
            "password": "xyz",
            "role": "EMPLOYEE",
        },
    )

    assert response.status_code == 422
    assert "xyz" not in response.text
    detail = response.json()["detail"][0]
    assert detail["loc"] == ["body", "password"]
    assert "input" not in detail


def test_create_user_rejects_blank_name(client: TestClient) -> None:
    admin = register_company(client)

    response = client.post(
        "/api/v1/users",
        headers=auth_headers(admin["access_token"]),
        json={
            "name": "   ",
            "email": "func@empresa-a.com",
            "password": "senha-segura-123",
            "role": "EMPLOYEE",
        },
    )

    assert response.status_code == 422


def test_login_success(client: TestClient) -> None:
    register_company(client)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@empresa-a.com", "password": "senha-segura-123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "ADMIN"


def test_login_wrong_password_returns_401(client: TestClient) -> None:
    register_company(client)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@empresa-a.com", "password": "senha-errada"},
    )

    assert response.status_code == 401


def test_login_inactive_user_returns_401(client: TestClient, db_session: Session) -> None:
    admin = register_company(client)
    created = create_user(
        client, admin["access_token"], name="Inativo", email="inativo@empresa-a.com"
    )

    user = db_session.get(User, UUID(created["id"]))
    user.is_active = False
    db_session.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "inativo@empresa-a.com", "password": "senha-segura-123"},
    )

    assert response.status_code == 401


def test_me_returns_authenticated_user(client: TestClient) -> None:
    admin = register_company(client)

    response = client.get("/api/v1/auth/me", headers=auth_headers(admin["access_token"]))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == admin["user"]["id"]
    assert body["company_id"] == admin["company"]["id"]
    assert body["role"] == "ADMIN"
    assert "password_hash" not in body


def test_me_rejects_invalid_token(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me", headers=auth_headers("token-invalido"))

    assert response.status_code == 401


def test_me_rejects_expired_token(client: TestClient) -> None:
    admin = register_company(client)
    settings = get_settings()
    expired_token = jwt.encode(
        {
            "sub": admin["user"]["id"],
            "company_id": admin["company"]["id"],
            "role": "ADMIN",
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    response = client.get("/api/v1/auth/me", headers=auth_headers(expired_token))

    assert response.status_code == 401


def test_admin_lists_only_users_from_own_company(client: TestClient) -> None:
    admin_a = register_company(client)
    admin_b = register_company(
        client,
        company_name="Empresa B",
        cnpj="22.333.444/0001-81",
        admin_name="Admin B",
        admin_email="admin@empresa-b.com",
    )
    create_user(client, admin_a["access_token"], name="Funcionario A", email="a@empresa-a.com")
    create_user(client, admin_b["access_token"], name="Funcionario B", email="b@empresa-b.com")

    response = client.get("/api/v1/users", headers=auth_headers(admin_a["access_token"]))

    assert response.status_code == 200
    emails = {user["email"] for user in response.json()}
    assert emails == {"admin@empresa-a.com", "a@empresa-a.com"}
    assert "b@empresa-b.com" not in emails


def test_admin_create_user_forces_own_company(client: TestClient) -> None:
    admin_a = register_company(client)
    admin_b = register_company(
        client,
        company_name="Empresa B",
        cnpj="22.333.444/0001-81",
        admin_name="Admin B",
        admin_email="admin@empresa-b.com",
    )

    created = create_user(
        client, admin_a["access_token"], name="Funcionario A", email="a@empresa-a.com"
    )

    assert created["company_id"] == admin_a["company"]["id"]
    assert created["company_id"] != admin_b["company"]["id"]

    response = client.post(
        "/api/v1/users",
        headers=auth_headers(admin_a["access_token"]),
        json={
            "name": "Intruso",
            "email": "intruso@empresa-a.com",
            "password": "senha-segura-123",
            "role": "EMPLOYEE",
            "company_id": admin_b["company"]["id"],
        },
    )
    assert response.status_code == 422


def test_employee_has_forbidden_access_to_users(client: TestClient) -> None:
    admin = register_company(client)
    create_user(client, admin["access_token"], name="Funcionario", email="func@empresa-a.com")

    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": "func@empresa-a.com", "password": "senha-segura-123"},
    )
    employee_token = login_response.json()["access_token"]
    headers = auth_headers(employee_token)

    assert client.get("/api/v1/users", headers=headers).status_code == 403
    assert (
        client.post(
            "/api/v1/users",
            headers=headers,
            json={
                "name": "Outro",
                "email": "outro@empresa-a.com",
                "password": "senha-segura-123",
                "role": "EMPLOYEE",
            },
        ).status_code
        == 403
    )
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
