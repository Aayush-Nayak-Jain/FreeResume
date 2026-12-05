"""Post-Deployment Smoke Test Script (Phase 10).

Verifies live Render backend + Vercel frontend health, security headers,
readiness probes, and optional end-to-end auth + GDPR cleanup.

Usage:
    python scripts/smoke_test.py --backend-url https://freeresume-api.onrender.com --frontend-url https://freeresume.vercel.app
"""

import argparse
import sys
import uuid

import httpx


def check_backend(client: httpx.Client, base_url: str, full_auth: bool = False) -> None:
    base = base_url.rstrip("/")

    # 1. Root endpoint
    r_root = client.get(f"{base}/")
    assert r_root.status_code == 200, f"Root check failed: {r_root.status_code}"
    print(f"[OK] GET / -> {r_root.status_code}")

    # 2. Liveness & Security Headers
    r_health = client.get(f"{base}/api/v1/health")
    assert r_health.status_code == 200, f"Health check failed: {r_health.status_code}"
    assert r_health.headers.get("X-Content-Type-Options") == "nosniff", "Missing nosniff header"
    assert r_health.headers.get("X-Frame-Options") == "DENY", "Missing X-Frame-Options header"
    print(f"[OK] GET /api/v1/health -> {r_health.status_code} (security headers verified)")

    # 3. Readiness probe
    r_ready = client.get(f"{base}/api/v1/health/ready")
    assert r_ready.status_code == 200, f"Readiness check failed: {r_ready.status_code}"
    print(f"[OK] GET /api/v1/health/ready -> {r_ready.status_code}")

    # 4. Optional disposable auth + GDPR cleanup check
    if full_auth:
        email = f"smoke.{uuid.uuid4().hex[:8]}@example.com"
        r_reg = client.post(
            f"{base}/api/v1/auth/register",
            json={
                "email": email,
                "password": "SmokePassword123!",
                "full_name": "Smoke Tester",
                "role": "candidate",
            },
        )
        assert r_reg.status_code == 201, f"Register failed: {r_reg.status_code}"
        token = r_reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        r_me = client.get(f"{base}/api/v1/auth/me", headers=headers)
        assert r_me.status_code == 200, f"/auth/me failed: {r_me.status_code}"

        r_del = client.request(
            "DELETE",
            f"{base}/api/v1/users/me",
            headers=headers,
            json={"confirm_permanent_deletion": True},
        )
        assert r_del.status_code == 200, f"Cleanup DELETE /users/me failed: {r_del.status_code}"
        print("[OK] Full auth + GDPR cleanup flow verified")


def check_frontend(client: httpx.Client, frontend_url: str) -> None:
    url = frontend_url.rstrip("/")
    r = client.get(f"{url}/")
    assert r.status_code == 200, f"Frontend check failed: {r.status_code}"
    print(f"[OK] GET {url}/ -> {r.status_code}")


def main() -> int:
    parser = argparse.ArgumentParser(description="FreeResume Deployment Smoke Tests")
    parser.add_argument("--backend-url", required=True, help="Deployed backend base URL")
    parser.add_argument("--frontend-url", default="", help="Optional deployed frontend URL")
    parser.add_argument(
        "--full-auth-check",
        action="store_true",
        help="Run disposable registration + /auth/me + GDPR delete cleanup",
    )
    args = parser.parse_args()

    # 60s timeout accounts for Render free-tier cold start
    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        check_backend(client, args.backend_url, full_auth=args.full_auth_check)
        if args.frontend_url:
            check_frontend(client, args.frontend_url)

    print("All deployment smoke tests passed!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
