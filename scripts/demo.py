import uuid

import httpx


BASE_URL = "http://localhost:8000"


def main() -> None:
    email = f"demo_{uuid.uuid4().hex[:8]}@example.com"
    password = "demopass123"

    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        health = client.get("/health")
        health.raise_for_status()
        print("1. Health probe")
        print("  /health:", health.json())

        ready = client.get("/ready")
        print("  /ready:", ready.status_code, ready.json())

        registered = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password},
        )
        registered.raise_for_status()

        login = client.post(
            "/api/v1/auth/login",
            data={"username": email, "password": password},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("2. Register + login")
        print("  registered:", email)
        print("  JWT:", token[:24] + "...")

        ping = client.get("/gateway/ping", headers=headers)
        ping.raise_for_status()
        print("3. JWT ping")
        print("  body:", ping.json())
        print("  X-Request-ID:", ping.headers.get("x-request-id"))
        print("  X-RateLimit-*:", {
            "limit": ping.headers.get("x-ratelimit-limit"),
            "remaining": ping.headers.get("x-ratelimit-remaining"),
            "reset": ping.headers.get("x-ratelimit-reset"),
        })

        key_response = client.post(
            "/api/v1/api-keys",
            json={"name": "Recruiter demo"},
            headers=headers,
        )
        key_response.raise_for_status()
        key = key_response.json()
        print("4. API key")
        print("  key:", key["raw_key"])
        print("  prefix:", key["prefix"])

        key_ping = client.get(
            "/gateway/ping",
            headers={"X-API-Key": key["raw_key"]},
        )
        key_ping.raise_for_status()
        print("  X-API-Key ping:", key_ping.status_code, key_ping.json())

        print("5. Burst rate-limit check")
        limited = None
        for _ in range(105):
            limited = client.get("/gateway/ping", headers=headers)
            if limited.status_code == 429:
                break
        print("  status:", limited.status_code)
        print("  Retry-After:", limited.headers.get("retry-after"))
        print("  body:", limited.json())

        plan_update = client.patch(
            "/api/v1/me/plan",
            json={"plan": "enterprise"},
            headers=headers,
        )
        plan_update.raise_for_status()
        print("  switched to:", plan_update.json()["plan_id"])

        downstream = client.get("/gateway/downstream", headers=headers)
        print("6. Downstream /gateway/downstream")
        print("  status:", downstream.status_code, downstream.json())

        timeout = client.get(
            "/gateway/downstream?delay=8",
            headers=headers,
        )
        print("7. Downstream 504")
        print("  status:", timeout.status_code, timeout.json())

        analytics = client.get(
            "/api/v1/analytics/overview",
            headers=headers,
        )
        analytics.raise_for_status()
        print("8. Analytics overview")
        print("  body:", analytics.json())


if __name__ == "__main__":
    main()
