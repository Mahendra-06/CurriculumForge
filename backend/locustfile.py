import uuid

from locust import HttpUser, between, tag, task


def _register_and_get_headers(client, prefix: str = "loadtest") -> dict[str, str]:
    """Register a unique load-test user and return Bearer auth headers."""
    unique = uuid.uuid4().hex[:10]
    email = f"{prefix}_{unique}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "LoadTestPassword123!",
            "name": f"Load Tester {unique}",
        },
        name="/api/v1/auth/register",
    )
    if resp.status_code in (200, 201):
        token = resp.json().get("access_token", "")
        return {"Authorization": f"Bearer {token}"}
    return {}


class HealthUser(HttpUser):
    """Lightweight health check traffic."""

    weight = 1
    wait_time = between(1, 2)

    @tag("health")
    @task
    def check_health(self):
        self.client.get("/api/v1/health", name="/api/v1/health")


class DashboardReaderUser(HttpUser):
    """Simulates authenticated users browsing dashboard, profile, and library."""

    weight = 5
    wait_time = between(1, 3)

    def on_start(self):
        self.headers = _register_and_get_headers(self.client, "reader")

    @tag("auth", "dashboard")
    @task(2)
    def get_me(self):
        self.client.get("/api/v1/auth/me", headers=self.headers, name="/api/v1/auth/me")

    @tag("dashboard", "courses")
    @task(5)
    def list_courses(self):
        self.client.get("/api/v1/courses", headers=self.headers, name="/api/v1/courses")

    @tag("dashboard", "library")
    @task(2)
    def list_documents(self):
        self.client.get(
            "/api/v1/library/documents",
            headers=self.headers,
            name="/api/v1/library/documents",
        )

    @tag("dashboard", "library")
    @task(1)
    def search_library(self):
        self.client.get(
            "/api/v1/library/search?q=cloud",
            headers=self.headers,
            name="/api/v1/library/search",
        )


class CourseAuthorUser(HttpUser):
    """Simulates authenticated users creating, updating, duplicating, and deleting courses."""

    weight = 2
    wait_time = between(1, 3)

    def on_start(self):
        self.headers = _register_and_get_headers(self.client, "author")

    @tag("crud", "courses")
    @task
    def course_crud_cycle(self):
        create_resp = self.client.post(
            "/api/v1/courses",
            headers=self.headers,
            json={
                "title": f"Cloud Computing {uuid.uuid4().hex[:6]}",
                "level": "intermediate",
                "duration_weeks": 12,
                "hours_per_week": 4,
                "audience": "Undergraduate CS students",
                "objectives": [
                    "Understand distributed cloud architectures",
                    "Deploy containerized workloads",
                ],
                "industry_focus": "Cloud & DevOps",
            },
            name="/api/v1/courses [POST]",
        )
        if create_resp.status_code != 201:
            return
        course_id = create_resp.json()["id"]

        self.client.get(
            f"/api/v1/courses/{course_id}",
            headers=self.headers,
            name="/api/v1/courses/{id} [GET]",
        )
        self.client.patch(
            f"/api/v1/courses/{course_id}",
            headers=self.headers,
            json={"hours_per_week": 5},
            name="/api/v1/courses/{id} [PATCH]",
        )
        dup_resp = self.client.post(
            f"/api/v1/courses/{course_id}/duplicate",
            headers=self.headers,
            name="/api/v1/courses/{id}/duplicate",
        )
        if dup_resp.status_code == 201:
            dup_id = dup_resp.json()["id"]
            self.client.delete(
                f"/api/v1/courses/{dup_id}",
                headers=self.headers,
                name="/api/v1/courses/{id} [DELETE]",
            )
        self.client.delete(
            f"/api/v1/courses/{course_id}",
            headers=self.headers,
            name="/api/v1/courses/{id} [DELETE]",
        )


class AIGenerationUser(HttpUser):
    """Simulates users triggering AI brief drafting and async curriculum generation."""

    weight = 1
    wait_time = between(2, 5)

    def on_start(self):
        self.headers = _register_and_get_headers(self.client, "ai")

    @tag("ai", "brief")
    @task(1)
    def draft_brief(self):
        self.client.post(
            "/api/v1/courses/brief/draft",
            headers=self.headers,
            json={
                "title": "Cloud Computing",
                "description": "Introductory cloud infrastructure and virtualization",
                "preset": "university",
                "level": "intermediate",
                "duration_weeks": 12,
                "hours_per_week": 4,
            },
            name="/api/v1/courses/brief/draft",
        )

    @tag("ai", "generation")
    @task(1)
    def start_and_poll_generation(self):
        create_resp = self.client.post(
            "/api/v1/courses",
            headers=self.headers,
            json={
                "title": f"Machine Learning {uuid.uuid4().hex[:6]}",
                "level": "intermediate",
                "duration_weeks": 8,
                "hours_per_week": 4,
                "audience": "Software engineers",
                "objectives": ["Build and evaluate supervised ML models"],
                "industry_focus": "AI Engineering",
            },
            name="/api/v1/courses [POST]",
        )
        if create_resp.status_code != 201:
            return
        course_id = create_resp.json()["id"]

        gen_resp = self.client.post(
            f"/api/v1/courses/{course_id}/generate",
            headers=self.headers,
            name="/api/v1/courses/{id}/generate",
        )
        if gen_resp.status_code == 202:
            run_id = gen_resp.json()["run_id"]
            self.client.get(
                f"/api/v1/runs/{run_id}",
                headers=self.headers,
                name="/api/v1/runs/{run_id}",
            )
