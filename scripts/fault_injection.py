"""Actual container outages against the local DEMO deployment, with guaranteed restart."""

import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import httpx
from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")


def compose(*args):
    subprocess.run(
        ["docker", "compose", *args], cwd=root, check=True, capture_output=True
    )


def wait_until(fn, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = fn()
            if result:
                return result
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError("Recovery condition timed out")


def main():
    results = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "scope": "local DEMO Docker deployment only",
    }
    with httpx.Client(
        base_url="http://127.0.0.1:8000/api/v1", trust_env=False, timeout=15
    ) as c:
        login = c.post(
            "/auth/login",
            json={"username": "admin", "password": os.environ["DEMO_PASSWORD"]},
        )
        login.raise_for_status()
        h = {"Authorization": "Bearer " + login.json()["access_token"]}
        eq = c.get("/equipment", headers=h).json()["data"][0]
        try:
            compose("stop", "redis")
            response = c.get("/dashboard/summary", headers=h)
            assert response.status_code == 200, response.text
            readiness = c.get("/ready")
            assert readiness.status_code == 503
            results["redis_outage"] = {
                "dashboard_status": response.status_code,
                "ready": readiness.json(),
                "cache": response.json()["cache"],
            }
        finally:
            compose("start", "redis")
        wait_until(lambda: c.get("/ready").status_code == 200)
        try:
            compose("stop", "mongo")
            assert c.get("/ready").status_code == 503
            event = "fault-" + uuid4().hex
            payload = {
                "event_id": event,
                "equipment_id": eq["id"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "temperature": 45,
                "power": 500,
                "vibration": 1,
                "runtime_hours": 100,
                "source": "SIMULATED",
            }
            accepted = c.post(
                "/telemetry/ingest",
                headers={"X-API-Key": os.environ["SIMULATOR_API_KEY"]},
                json=payload,
            )
            assert accepted.status_code == 202 and accepted.json()["accepted"] == 1
            assert (
                c.get(
                    "/equipment/" + eq["id"] + "/telemetry/history", headers=h
                ).status_code
                == 503
            )

            def failed():
                events = c.get("/admin/outbox", headers=h).json()["data"]
                return next(
                    (
                        x
                        for x in events
                        if x["id"] == "telemetry:" + event and x["status"] == "FAILED"
                    ),
                    None,
                )

            failure = wait_until(failed)
            results["mongo_outage"] = {
                "accepted": accepted.json(),
                "outbox_status": failure["status"],
                "attempts": failure["attempts"],
                "has_error": bool(failure["last_error"]),
            }
        finally:
            compose("start", "mongo")
        wait_until(lambda: c.get("/ready").status_code == 200)

        def recovered():
            r = c.get(
                "/equipment/" + eq["id"] + "/telemetry/history?page_size=100", headers=h
            )
            return r.status_code == 200 and any(
                x["event_id"] == event for x in r.json()["data"]
            )

        wait_until(recovered)
        results["recovered"] = {
            "all_dependencies_up": True,
            "queued_event_persisted_in_mongo": True,
        }
    out = root / "docs/evidence/fault-injection.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
