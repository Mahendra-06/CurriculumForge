from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str, name: str = "Test User") -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "name": name},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _sample_course_payload(title: str = "Applied ML Engineering") -> dict:
    return {
        "title": title,
        "level": "intermediate",
        "duration_weeks": 12,
        "hours_per_week": 6,
        "audience": "Software engineers",
        "objectives": ["Build ML pipelines", "Deploy models"],
        "industry_focus": "SaaS",
    }


def test_course_crud_and_ownership_isolation(client: TestClient) -> None:
    headers_a = _auth_headers(client, "usera@example.com", "User A")
    headers_b = _auth_headers(client, "userb@example.com", "User B")

    # Create course as User A
    create_res = client.post("/api/v1/courses", json=_sample_course_payload(), headers=headers_a)
    assert create_res.status_code == 201
    course = create_res.json()
    course_id = course["id"]
    assert course["status"] == "draft"
    assert course["latest_version_no"] is None

    # User A can list and fetch
    list_a = client.get("/api/v1/courses", headers=headers_a)
    assert list_a.status_code == 200
    assert list_a.json()["total"] == 1

    get_a = client.get(f"/api/v1/courses/{course_id}", headers=headers_a)
    assert get_a.status_code == 200
    assert get_a.json()["title"] == "Applied ML Engineering"

    # User B cannot see, get, update, duplicate, or delete User A's course
    list_b = client.get("/api/v1/courses", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    assert client.get(f"/api/v1/courses/{course_id}", headers=headers_b).status_code == 404
    assert (
        client.patch(f"/api/v1/courses/{course_id}", json={"title": "Hacked"}, headers=headers_b).status_code
        == 404
    )
    assert client.post(f"/api/v1/courses/{course_id}/duplicate", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/courses/{course_id}", headers=headers_b).status_code == 404

    # User A can update, duplicate, search, and delete
    patch_a = client.patch(
        f"/api/v1/courses/{course_id}",
        json={"duration_weeks": 14, "status": "archived"},
        headers=headers_a,
    )
    assert patch_a.status_code == 200
    assert patch_a.json()["duration_weeks"] == 14
    assert patch_a.json()["status"] == "archived"

    dup_a = client.post(f"/api/v1/courses/{course_id}/duplicate", headers=headers_a)
    assert dup_a.status_code == 201
    assert dup_a.json()["title"] == "Applied ML Engineering (Copy)"

    search_a = client.get("/api/v1/courses?q=Copy&level=intermediate", headers=headers_a)
    assert search_a.status_code == 200
    assert search_a.json()["total"] == 1

    del_a = client.delete(f"/api/v1/courses/{course_id}", headers=headers_a)
    assert del_a.status_code == 204
    assert client.get(f"/api/v1/courses/{course_id}", headers=headers_a).status_code == 404
