from datetime import timedelta
from uuid import uuid4
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import select, func
from app.models import Equipment, Reservation, User, now
from app.db import Session, mongo
from app.catalog_seed import seed_catalog, CATALOG
from .test_business import client, headers, get, post


def test_simulator_power_scales_with_teaching_device_rating():
    from types import SimpleNamespace
    from app.simulator import sample

    for power in [60, 400, 7500]:
        eq = SimpleNamespace(id=str(uuid4()), rated_power=power)
        for tick in [0, 20, 100]:
            normal = sample(eq, tick)
            assert 0.4 * power <= normal["power"] <= 0.6 * power
            assert normal["source"] == "SIMULATED"
        assert sample(eq, 0, True)["power"] > 1.2 * power


def setup_equipment(client, h, student_access=True):
    lab = post(client, "/labs", h, {"name": "V2 " + uuid4().hex[:8]}).json()
    eq = post(
        client,
        "/equipment",
        h,
        {
            "name": "V2 Teaching " + uuid4().hex[:8],
            "asset_code": "V2-" + uuid4().hex[:12],
            "lab_id": lab["id"],
            "rated_power": 1000,
            "student_access": student_access,
        },
    ).json()
    return lab, eq


def test_reservation_move_permissions_conflict_and_versions(client, headers):
    h = headers["admin"]
    s = headers["student"]
    lab, eq = setup_equipment(client, h)
    start = (now() + timedelta(days=5)).replace(
        hour=2, minute=0, second=0, microsecond=0
    )
    body = {
        "equipment_id": eq["id"],
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "purpose": "V2 drag selection",
    }
    r = post(client, "/reservations", s, body, str(uuid4()))
    assert r.status_code == 201, r.text
    b = r.json()
    b = post(client, f"/reservations/{b['id']}/approve", h).json()
    moved = {
        **body,
        "start_at": (start + timedelta(days=1)).isoformat(),
        "end_at": (start + timedelta(days=1, hours=1)).isoformat(),
        "expected_version": b["version"],
    }
    r = client.patch("/api/v1/reservations/" + b["id"], headers=s, json=moved)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["status"] == "PENDING" and b["version"] == 3
    assert (
        client.patch(
            "/api/v1/reservations/" + b["id"],
            headers=headers["technician"],
            json={**moved, "expected_version": 3},
        ).status_code
        == 403
    )
    conflict = {
        **body,
        "start_at": (start + timedelta(days=1, hours=1)).isoformat(),
        "end_at": (start + timedelta(days=1, hours=2)).isoformat(),
    }
    assert post(client, "/reservations", s, conflict, str(uuid4())).status_code == 201
    r = client.patch(
        "/api/v1/reservations/" + b["id"],
        headers=s,
        json={**conflict, "expected_version": 3},
    )
    assert r.status_code == 409, r.text
    actual = get(client, "/reservations/" + b["id"], s)
    assert actual["version"] == 3 and actual["start_at"] == b["start_at"]
    assert (
        client.patch(
            "/api/v1/reservations/" + b["id"], headers=s, json=moved
        ).status_code
        == 409
    )
    blocked = client.delete("/api/v1/equipment/" + eq["id"], headers=h)
    assert blocked.status_code == 409 and "预约" in blocked.json()["error"]["message"]
    edited = client.patch(
        "/api/v1/equipment/" + eq["id"], headers=h,
        json={k: v for k, v in {**eq, "status": "DISABLED"}.items()
              if k in {"asset_code", "name", "lab_id", "category", "model", "manufacturer",
                       "rated_power", "status", "student_access", "usage_notes"}},
    )
    assert edited.status_code == 409 and "预约" in edited.json()["error"]["message"]
    available = get(
        client,
        f"/equipment/{eq['id']}/availability?from={quote(start.isoformat())}&to={quote((start + timedelta(days=2)).isoformat())}",
        s,
    )
    assert all(x["can_edit"] and x["version"] for x in available["occupied"])

    def move_once(i):
        data = {
            **body,
            "expected_version": 3,
            "start_at": (start + timedelta(days=2 + i)).isoformat(),
            "end_at": (start + timedelta(days=2 + i, hours=1)).isoformat(),
        }
        return client.patch(
            "/api/v1/reservations/" + b["id"], headers=s, json=data
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(move_once, range(2)))
    assert sorted(codes) == [200, 409]


def test_analytics_calculations_use_facts_and_separate_demo(client, headers):
    h = headers["admin"]
    lab, eq = setup_equipment(client, h)
    start = (now() - timedelta(days=1)).replace(
        hour=2, minute=0, second=0, microsecond=0
    )
    with Session() as db:
        student = db.scalar(select(User).where(User.username == "student"))
        db.add(
            Reservation(
                equipment_id=eq["id"],
                user_id=student.id,
                start_at=start,
                end_at=start + timedelta(hours=2),
                status="COMPLETED",
                purpose="DEMO analytic fixture",
                source="DEMO",
                idempotency_key=str(uuid4()),
            )
        )
        db.commit()
    for i in range(2):
        mongo.telemetry_events.insert_one(
            {
                "event_id": str(uuid4()),
                "equipment_id": eq["id"],
                "timestamp": start + timedelta(minutes=i),
                "temperature": 40,
                "power": 1000,
                "vibration": 1,
                "health_score": 100,
                "source": "SIMULATED",
            }
        )
    r = get(client, "/analytics/overview?range=7d&lab_id=" + lab["id"], h)
    assert r["summary"]["booked_hours"] == 2 and r["summary"]["demo_reservations"] == 1
    assert r["previous"]["reservations"] == 0 and r["energy"]["estimated_kwh"] == 0.017
    assert sum(x[2] for x in r["heatmap"]) == 2
    assert r["equipment_ranking"][0]["booked_hours"] == 2
    assert (
        client.get("/api/v1/analytics/overview", headers=headers["student"]).status_code
        == 403
    )
    assert (
        client.get("/api/v1/analytics/overview?range=bad", headers=h).status_code == 422
    )


def test_teaching_catalog_is_idempotent_and_respects_student_access(client, headers):
    seed_catalog(include_history=True)
    with Session() as db:
        count = db.scalar(
            select(func.count())
            .select_from(Equipment)
            .where(Equipment.asset_code.like("EDU-%"))
        )
        assert count == len(CATALOG) == 28
        first = db.scalar(select(Equipment).where(Equipment.asset_code == "EDU-0001"))
        first.name = "保留用户自定义资源名"
        first.status = "DISABLED"
        db.commit()
        first_id = first.id
        histories = db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(Reservation.source == "DEMO")
        )
    seed_catalog(include_history=True)
    with Session() as db:
        assert (
            db.get(Equipment, first_id).name == "保留用户自定义资源名"
            and db.get(Equipment, first_id).status == "DISABLED"
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(Reservation)
                .where(Reservation.source == "DEMO")
            )
            == histories
        )
    meta = get(client, "/catalog/metadata", headers["student"])
    assert meta["total"] >= 28
    lab, private = setup_equipment(client, headers["admin"], student_access=False)
    assert (
        get(client, "/equipment?q=" + private["asset_code"], headers["student"])[
            "pagination"
        ]["total"]
        == 0
    )
    assert (
        client.get(
            "/api/v1/equipment/" + private["id"], headers=headers["student"]
        ).status_code
        == 403
    )
