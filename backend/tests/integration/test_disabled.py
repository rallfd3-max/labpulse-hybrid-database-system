from uuid import uuid4
from app.models import now
from app.worker import run_once
from .test_business import client, headers, get, post, device


def test_queued_telemetry_cannot_reactivate_disabled_asset(client, headers):
    eq = device(client, headers["admin"], 9)
    assert (
        client.delete(
            "/api/v1/equipment/" + eq["id"], headers=headers["admin"]
        ).status_code
        == 200
    )
    payload = {
        "event_id": str(uuid4()),
        "equipment_id": eq["id"],
        "timestamp": now().isoformat(),
        "temperature": 40,
        "power": 500,
        "vibration": 1,
        "runtime_hours": 100,
        "source": "SIMULATED",
    }
    assert (
        post(
            client,
            "/telemetry/ingest",
            {"X-API-Key": "isolated-simulator-test-key"},
            payload,
        ).status_code
        == 202
    )
    assert run_once()
    assert (
        get(client, "/equipment/" + eq["id"], headers["admin"])["status"] == "DISABLED"
    )
