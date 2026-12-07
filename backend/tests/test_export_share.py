from fastapi.testclient import TestClient

from tests.test_versions import _sample_curriculum


def test_export_pdf_docx_and_share_links(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "exp@example.com", "password": "Password123!", "name": "Exporter"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    c_res = client.post(
        "/api/v1/courses",
        json={
            "title": "Cloud Native DevOps",
            "level": "beginner",
            "duration_weeks": 4,
            "hours_per_week": 5,
            "audience": "Students",
            "objectives": ["Containerize apps"],
            "industry_focus": "Cloud",
        },
        headers=headers,
    )
    course_id = c_res.json()["id"]

    # Save version 1
    v_res = client.put(
        f"/api/v1/courses/{course_id}/versions",
        json={"content_json": _sample_curriculum("Cloud Native curriculum", weeks=4)},
        headers=headers,
    )
    assert v_res.status_code == 200

    # Export PDF
    pdf_res = client.get(f"/api/v1/courses/{course_id}/export?format=pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")

    # Export DOCX
    docx_res = client.get(f"/api/v1/courses/{course_id}/export?format=docx", headers=headers)
    assert docx_res.status_code == 200
    assert "wordprocessingml" in docx_res.headers["content-type"]
    assert docx_res.content.startswith(b"PK")  # DOCX is a ZIP archive

    # Create share link & access publicly without auth
    share_res = client.post(f"/api/v1/courses/{course_id}/share", headers=headers)
    assert share_res.status_code == 201
    token = share_res.json()["token"]

    pub_res = client.get(f"/api/v1/public/share/{token}")
    assert pub_res.status_code == 200
    assert pub_res.json()["course_title"] == "Cloud Native DevOps"

    # Revoke share link
    rev_res = client.delete(f"/api/v1/courses/{course_id}/share", headers=headers)
    assert rev_res.status_code == 204
    assert client.get(f"/api/v1/public/share/{token}").status_code == 404
