from fastapi.testclient import TestClient


def register_user(
    client: TestClient,
    *,
    email: str = "owner@example.com",
    password: str = "Password123!",
    display_name: str = "Owner",
) -> dict[str, object]:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": display_name,
        },
    )
    assert response.status_code == 201
    return response.json()
