from uuid import uuid4
from datetime import timedelta
from sqlalchemy import select
from app.db import Session, mongo
from app.models import Equipment, User, Technician, now
from app.worker import check_offline, run_once
from .test_business import client, headers, get, post, device


def test_user_role_update_revokes_previous_session(client, headers):
    name = "test-" + uuid4().hex[:10]
    h = headers["admin"]
    response = post(
        client,
        "/users",
        h,
        {
            "username": name,
            "email": name + "@labpulse.example",
            "display_name": "测试身份",
            "password": "Isolated-Test-Password!",
            "role": "STUDENT",
        },
    )
    assert response.status_code == 201
    user = response.json()
    login = post(
        client,
        "/auth/login",
        {},
        {"username": name, "password": "Isolated-Test-Password!"},
    ).json()
    own = {"Authorization": "Bearer " + login["access_token"]}
    assert (
        client.patch(
            "/api/v1/users/" + user["id"],
            headers=own,
            json={"display_name": "恶意升级", "role": "ADMIN"},
        ).status_code
        == 403
    )
    response = client.patch(
        "/api/v1/users/" + user["id"],
        headers=h,
        json={"display_name": "测试维修员", "role": "TECHNICIAN"},
    )
    assert response.status_code == 200, response.text
    assert client.get("/api/v1/auth/me", headers=own).status_code == 401
    with Session() as db:
        assert db.get(Technician, user["id"]) is not None


def test_lab_hours_and_part_disable_validation(client, headers):
    h = headers["admin"]
    assert (
        post(
            client,
            "/labs",
            h,
            {
                "name": "Invalid lab",
                "opening_hours": {
                    "start": "23:00",
                    "end": "08:00",
                    "timezone": "Bad/Timezone",
                },
            },
        ).status_code
        == 422
    )
    lab = {"id": device(client, h)["lab_id"]}
    assert client.delete("/api/v1/labs/" + lab["id"], headers=h).status_code == 409
    part = post(
        client,
        "/inventory/parts",
        h,
        {"sku": "DISABLED-" + uuid4().hex, "name": "停用测试备件"},
    ).json()
    assert (
        client.delete("/api/v1/inventory/parts/" + part["id"], headers=h).status_code
        == 200
    )
    assert (
        post(
            client,
            "/inventory/transactions",
            h,
            {
                "spare_part_id": part["id"],
                "kind": "RECEIPT",
                "quantity": 1,
                "note": "disabled reject",
            },
            str(uuid4()),
        ).status_code
        == 409
    )


def test_offline_is_detected_and_deduplicated(client, headers):
    eq = device(client, headers["admin"], 8)
    with Session() as db:
        obj = db.get(Equipment, eq["id"])
        obj.last_telemetry_at = now() - timedelta(minutes=10)
        obj.status = "AVAILABLE"
        db.commit()
    check_offline()
    check_offline()
    alerts = list(
        mongo.alert_events.find({"equipment_id": eq["id"], "metric_name": "offline"})
    )
    assert len(alerts) == 1 and alerts[0]["ticket_id"]
    assert (
        get(client, "/equipment/" + eq["id"], headers["admin"])["status"] == "OFFLINE"
    )
