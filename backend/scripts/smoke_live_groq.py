import json
import time
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8000/api/v1"


def main() -> None:
    email = f"smoke_{int(time.time())}@test.com"
    auth = httpx.post(
        f"{BASE}/auth/register",
        json={"email": email, "password": "Password123!", "name": "Smoke Test"},
        timeout=15,
    )
    auth.raise_for_status()
    token = auth.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    fixtures = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "sample_courses.json"
    courses = json.loads(fixtures.read_text(encoding="utf-8"))
    course_input = courses[4]  # 6-week course

    c_res = httpx.post(f"{BASE}/courses", json=course_input, headers=headers, timeout=15)
    c_res.raise_for_status()
    course_id = c_res.json()["id"]
    print(f"Created course {course_id}: {course_input['title']}")

    g_res = httpx.post(f"{BASE}/courses/{course_id}/generate", headers=headers, timeout=15)
    g_res.raise_for_status()
    run_id = g_res.json()["run_id"]
    print(f"Started generation run {run_id}")

    for _ in range(60):
        s_res = httpx.get(f"{BASE}/runs/{run_id}", headers=headers, timeout=15)
        s_res.raise_for_status()
        status_data = s_res.json()
        print(f"stage={status_data['stage']} status={status_data['status']}")
        if status_data["status"] in {"completed", "failed", "cancelled"}:
            print("Final run result:", json.dumps(status_data, indent=2))
            break
        time.sleep(2)


if __name__ == "__main__":
    main()
