from fastapi.testclient import TestClient

from app.core.config import get_settings


def test_register_login_me_refresh_logout(client: TestClient) -> None:
    # Register
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "Educator@Example.com", "password": "StrongPassword123", "name": "Ada Lovelace"},
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["user"]["email"] == "educator@example.com"
    assert reg_data["user"]["role"] == "educator"
    assert reg_data["access_token"]
    assert reg_data["refresh_token"]

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "educator@example.com", "password": "StrongPassword123", "name": "Ada"},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "email_taken"

    # /auth/me with bearer token
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {reg_data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "educator@example.com"

    # Login with wrong password fails
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "educator@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Login succeeds
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "educator@example.com", "password": "StrongPassword123"},
    )
    assert login.status_code == 200
    refresh_token = login.json()["refresh_token"]

    # Refresh rotates token
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != refresh_token

    # Old refresh token is now revoked
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert reused.status_code == 401

    # Logout revokes the new refresh token
    logout = client.post("/api/v1/auth/logout", json={"refresh_token": new_refresh})
    assert logout.status_code == 204

    after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert after_logout.status_code == 401


def test_google_login_flow(client: TestClient, monkeypatch) -> None:
    # 1. Missing GOOGLE_CLIENT_ID returns 503
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    get_settings.cache_clear()
    try:
        res_unconfigured = client.post(
            "/api/v1/auth/google",
            json={"id_token": "dummy-google-id-token-value-123456"},
        )
        assert res_unconfigured.status_code == 503

        # 2. Configured client ID + valid Google claims creates/signs in user
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
        get_settings.cache_clear()

        def _mock_verify(token: str, client_id: str) -> dict:
            if token == "unverified-token-value-123456":
                return {"email": "unverified@example.com", "email_verified": False}
            return {
                "email": "GoogleUser@Example.com",
                "email_verified": True,
                "name": "Google Educator",
            }

        monkeypatch.setattr("app.api.auth.verify_google_id_token", _mock_verify)

        unverified = client.post(
            "/api/v1/auth/google",
            json={"id_token": "unverified-token-value-123456"},
        )
        assert unverified.status_code == 401

        first = client.post(
            "/api/v1/auth/google",
            json={"id_token": "valid-google-id-token-value-123456"},
        )
        assert first.status_code == 200
        data1 = first.json()
        assert data1["user"]["email"] == "googleuser@example.com"
        assert data1["user"]["name"] == "Google Educator"
        assert data1["access_token"]

        # Second login reuses the same user ID
        second = client.post(
            "/api/v1/auth/google",
            json={"id_token": "valid-google-id-token-value-123456"},
        )
        assert second.status_code == 200
        assert second.json()["user"]["id"] == data1["user"]["id"]

        # Google login with mismatched role is rejected
        mismatch_google = client.post(
            "/api/v1/auth/google",
            json={
                "id_token": "valid-google-id-token-value-123456",
                "mode": "login",
                "role": "student",
            },
        )
        assert mismatch_google.status_code == 403
        assert mismatch_google.json()["code"] == "role_mismatch"
    finally:
        get_settings.cache_clear()


def test_role_isolation_on_manual_login_and_register(client: TestClient) -> None:
    ed_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "prof@example.com",
            "password": "StrongPassword123",
            "name": "Prof",
            "role": "educator",
        },
    )
    assert ed_reg.status_code == 201

    st_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "student@example.com",
            "password": "StrongPassword123",
            "name": "Student",
            "role": "student",
        },
    )
    assert st_reg.status_code == 201

    # Educator email cannot sign in via Student toggle
    bad_student_login = client.post(
        "/api/v1/auth/login",
        json={"email": "prof@example.com", "password": "StrongPassword123", "role": "student"},
    )
    assert bad_student_login.status_code == 403
    assert bad_student_login.json()["code"] == "role_mismatch"

    # Student email cannot sign in via Educator toggle
    bad_educator_login = client.post(
        "/api/v1/auth/login",
        json={"email": "student@example.com", "password": "StrongPassword123", "role": "educator"},
    )
    assert bad_educator_login.status_code == 403
    assert bad_educator_login.json()["code"] == "role_mismatch"

    # Duplicate register across roles is blocked clearly
    cross_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "prof@example.com",
            "password": "StrongPassword123",
            "name": "Prof As Student",
            "role": "student",
        },
    )
    assert cross_reg.status_code == 409
    assert cross_reg.json()["code"] == "email_taken"
