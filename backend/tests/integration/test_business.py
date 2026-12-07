from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func, text
from sqlalchemy.exc import DBAPIError
from app.main import app
from app.db import Session, mongo, cache
from app.models import (
    Equipment,
    Ticket,
    Stock,
    StockTransaction,
    TicketEvent,
    Outbox,
    now,
)
from app.worker import run_once
from app.simulator import sample
from app import main, worker


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def auth(c, name="admin"):
    r = c.post(
        "/api/v1/auth/login",
        json={"username": name, "password": "Isolated-Test-Password!"},
    )
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="module")
def headers(client):
    return {
        name: auth(client, name)
        for name in ["admin", "student", "technician", "technician2"]
    }


def device(client, h, index=0):
    return client.get("/api/v1/equipment", headers=h).json()["data"][index]


def get(c, path, h):
    r = c.get("/api/v1" + path, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def post(c, path, h, data={}, key=None):
    return c.post(
        "/api/v1" + path,
        headers={**h, **({"Idempotency-Key": key} if key else {})},
        json=data,
    )


def test_ready_and_seed(client, headers):
    assert client.get("/api/v1/ready").json() == {
        "postgres": "UP",
        "mongo": "UP",
        "redis": "UP",
    }
    assert get(client, "/equipment", headers["admin"])["pagination"]["total"] == 10


def test_auth_and_rbac(client, headers):
    assert client.get("/api/v1/users").status_code == 401
    assert (
        post(
            client, "/auth/login", {}, {"username": "admin", "password": "wrong"}
        ).status_code
        == 401
    )
    for path in ["/users", "/maintenance/board", "/inventory/parts", "/alerts"]:
        assert (
            client.get("/api/v1" + path, headers=headers["student"]).status_code == 403
        )
    eq = device(client, headers["admin"])
    assert (
        client.get(
            "/api/v1/equipment/" + eq["id"] + "/health-overview",
            headers=headers["student"],
        ).status_code
        == 403
    )


def booking(eq, hour=2):
    start = (now() + timedelta(days=4)).replace(
        hour=hour, minute=0, second=0, microsecond=0
    )
    return {
        "equipment_id": eq["id"],
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "purpose": "Integration test",
    }


def test_20_concurrent_reservations_database_constraint(client, headers):
    h = headers["student"]
    eq = device(client, h)
    body = booking(eq)
    with ThreadPoolExecutor(max_workers=20) as pool:
        codes = list(
            pool.map(
                lambda _: (
                    post(client, "/reservations", h, body, str(uuid4())).status_code
                ),
                range(20),
            )
        )
    assert codes.count(201) == 1, codes
    assert codes.count(409) == 19, codes
    # Bypass application logic: exclusion constraint must itself reject an overlap.
    with Session() as db:
        existing = db.execute(
            text("SELECT id,user_id FROM reservations LIMIT 1")
        ).first()
        with pytest.raises(DBAPIError):
            db.execute(
                text(
                    "INSERT INTO reservations (id,equipment_id,user_id,start_at,end_at,status,purpose,idempotency_key,created_at) VALUES (:id,:eq,:user,:start,:end,'APPROVED','direct SQL',:key,now())"
                ),
                {
                    "id": str(uuid4()),
                    "eq": eq["id"],
                    "user": existing.user_id,
                    "start": body["start_at"],
                    "end": body["end_at"],
                    "key": str(uuid4()),
                },
            )
            db.commit()


def test_half_open_idempotency_and_conflict(client, headers):
    h = headers["student"]
    body = booking(device(client, h), 3)
    key = str(uuid4())
    a = post(client, "/reservations", h, body, key)
    b = post(client, "/reservations", h, body, key)
    assert a.status_code == b.status_code == 201, (a.text, b.text)
    assert a.json()["id"] == b.json()["id"]
    assert (
        post(
            client, "/reservations", h, {**body, "purpose": "changed"}, key
        ).status_code
        == 409
    )
    assert post(client, f"/reservations/{a.json()['id']}/approve", h).status_code == 403
    assert (
        post(
            client, f"/reservations/{a.json()['id']}/approve", headers["admin"]
        ).status_code
        == 200
    )
    assert post(client, f"/reservations/{a.json()['id']}/cancel", h).status_code == 200


def test_telemetry_dedup_and_repair_closed_loop(client, headers):
    h = headers["admin"]
    eq = device(client, h, 1)
    with Session() as db:
        payload = sample(db.get(Equipment, eq["id"]), 1, True)
    ingest_h = {"X-API-Key": "isolated-simulator-test-key"}
    r = post(client, "/telemetry/ingest", ingest_h, payload)
    assert r.status_code == 202, r.text
    assert r.json()["accepted"] == 1 and r.json()["duplicates"] == 0
    assert (
        post(client, "/telemetry/ingest", ingest_h, payload).json()["duplicates"] == 1
    )
    assert run_once()
    assert (
        mongo.telemetry_events.count_documents({"event_id": payload["event_id"]}) == 1
    )
    # Same readings, new event: active alert dedup keeps the same work orders.
    before = mongo.alert_events.count_documents({"equipment_id": eq["id"]})
    post(client, "/telemetry/ingest", ingest_h, {**payload, "event_id": str(uuid4())})
    assert run_once()
    assert mongo.alert_events.count_documents({"equipment_id": eq["id"]}) == before
    overview = get(client, f"/equipment/{eq['id']}/health-overview", h)
    assert overview["latest"]["severity"] == "CRITICAL"
    assert len(overview["diagnostic"]["findings"]) >= 1
    tickets = [
        t
        for t in get(client, "/maintenance/tickets", h)["data"]
        if t["equipment_id"] == eq["id"]
    ]
    tech = get(client, "/maintenance/technicians", h)["data"][0]
    # Find the seeded technician identity independent of ordering.
    tech = next(
        t
        for t in get(client, "/maintenance/technicians", h)["data"]
        if "陈工" in t["display_name"]
    )
    for t in tickets:
        r = post(
            client,
            f"/maintenance/tickets/{t['id']}/transition",
            h,
            {
                "target_status": "ASSIGNED",
                "expected_version": t["version"],
                "assignee_id": tech["user_id"],
            },
        )
        assert r.status_code == 200, r.text
        t = r.json()
        assert (
            post(
                client,
                f"/maintenance/tickets/{t['id']}/transition",
                h,
                {"target_status": "IN_PROGRESS", "expected_version": 1},
            ).status_code
            == 409
        )
        assert (
            post(
                client,
                f"/maintenance/tickets/{t['id']}/transition",
                headers["technician2"],
                {"target_status": "IN_PROGRESS", "expected_version": t["version"]},
            ).status_code
            == 403
        )
        for target, actor in [
            ("IN_PROGRESS", "technician"),
            ("VERIFY", "technician"),
            ("RESOLVED", "admin"),
            ("CLOSED", "admin"),
        ]:
            r = post(
                client,
                f"/maintenance/tickets/{t['id']}/transition",
                headers[actor],
                {
                    "target_status": target,
                    "expected_version": t["version"],
                    "note": "更换轴承并完成检查",
                    "fault_cause": "轴承磨损",
                },
            )
            assert r.status_code == 200, r.text
            t = r.json()
    while run_once():
        pass
    assert (
        mongo.alert_events.count_documents({"equipment_id": eq["id"], "active": True})
        == 0
    )
    eq_after = get(client, f"/equipment/{eq['id']}", h)
    assert eq_after["status"] == "OFFLINE" and eq_after["health_score"] < 100
    normal = {
        **payload,
        "event_id": str(uuid4()),
        "timestamp": now().isoformat(),
        "temperature": 45,
        "vibration": 1,
        "power": 500,
        "sensor_readings": [],
    }
    post(client, "/telemetry/ingest", ingest_h, normal)
    assert run_once()
    assert get(client, f"/equipment/{eq['id']}", h)["status"] == "AVAILABLE"
    assert get(client, f"/equipment/{eq['id']}/service-history", h)["data"]
    summary = get(client, "/maintenance/operations/summary", h)
    assert (
        summary["completed"] >= len(tickets)
        and summary["mean_response_minutes"] is not None
    )


def test_stock_concurrency_idempotency_returns_ledger(client, headers):
    h = headers["admin"]
    p = post(
        client,
        "/inventory/parts",
        h,
        {
            "sku": "TEST-" + uuid4().hex,
            "name": "Test stock",
            "minimum_stock": 2,
            "reorder_quantity": 5,
        },
    ).json()
    receipt = {
        "spare_part_id": p["id"],
        "kind": "RECEIPT",
        "quantity": 5,
        "note": "test initial",
    }
    key = str(uuid4())
    a = post(client, "/inventory/transactions", h, receipt, key)
    b = post(client, "/inventory/transactions", h, receipt, key)
    assert a.status_code == b.status_code == 201 and a.json()["id"] == b.json()["id"]
    eq = device(client, h, 3)
    t = post(
        client,
        "/maintenance/tickets",
        h,
        {"equipment_id": eq["id"], "title": "Stock test"},
    ).json()
    issue = {
        "spare_part_id": p["id"],
        "ticket_id": t["id"],
        "kind": "ISSUE",
        "quantity": 1,
        "note": "parallel issue",
    }
    with ThreadPoolExecutor(max_workers=20) as pool:
        codes = list(
            pool.map(
                lambda _: (
                    post(
                        client, "/inventory/transactions", h, issue, str(uuid4())
                    ).status_code
                ),
                range(20),
            )
        )
    assert codes.count(201) == 5 and codes.count(409) == 15, codes
    with Session() as db:
        assert db.get(Stock, p["id"]).quantity_on_hand == 0
        with pytest.raises(DBAPIError):
            db.execute(
                text(
                    "UPDATE spare_part_transactions SET quantity=999 WHERE spare_part_id=:id"
                ),
                {"id": p["id"]},
            )
            db.commit()
    returned = {**issue, "kind": "RETURN", "quantity": 6}
    assert (
        post(client, "/inventory/transactions", h, returned, str(uuid4())).status_code
        == 409
    )
    assert (
        post(
            client,
            "/inventory/transactions",
            h,
            {**returned, "quantity": 2},
            str(uuid4()),
        ).status_code
        == 201
    )
    purchase = post(
        client,
        "/inventory/purchase-requests",
        h,
        {"spare_part_id": p["id"], "quantity": 10},
    ).json()
    assert (
        post(
            client, f"/inventory/purchase-requests/{purchase['id']}/approve", h
        ).status_code
        == 200
    )
    assert (
        post(
            client, f"/inventory/purchase-requests/{purchase['id']}/receive", h
        ).status_code
        == 200
    )
    assert (
        post(
            client, f"/inventory/purchase-requests/{purchase['id']}/receive", h
        ).status_code
        == 409
    )
    with Session() as db:
        assert db.get(Stock, p["id"]).quantity_on_hand == 12


def test_cache_hit_invalidation_and_failure(client, headers, monkeypatch):
    h = headers["admin"]
    cache.delete("dashboard:summary")
    assert get(client, "/dashboard/summary", h)["cache"] == "MISS"
    assert get(client, "/dashboard/summary", h)["cache"] == "HIT"
    post(client, "/labs", h, {"name": "Cache invalidation lab"})
    assert get(client, "/dashboard/summary", h)["cache"] == "MISS"
    from redis.exceptions import ConnectionError

    class BrokenCache:
        def get(self, *args):
            raise ConnectionError("injected Redis unavailable")

        def incr(self, *args):
            raise ConnectionError("injected Redis unavailable")

        def incrby(self, *args):
            raise ConnectionError("injected Redis unavailable")

    monkeypatch.setattr(main, "cache", BrokenCache())
    assert get(client, "/dashboard/summary", h)["total_equipment"] == 10


def test_worker_failure_retry_and_dead_letter(client, headers, monkeypatch):
    eq = device(client, headers["admin"], 5)
    with Session() as db:
        payload = sample(db.get(Equipment, eq["id"]), 1)
    post(
        client,
        "/telemetry/ingest",
        {"X-API-Key": "isolated-simulator-test-key"},
        payload,
    )
    original = worker.deliver

    def fail(*args):
        raise RuntimeError("injected Mongo delivery unavailable")

    monkeypatch.setattr(worker, "deliver", fail)
    assert run_once()
    with Session() as db:
        e = db.get(Outbox, "telemetry:" + payload["event_id"])
        assert e.status == "FAILED" and e.attempts == 1 and e.last_error
        e.next_attempt_at = now() - timedelta(seconds=1)
        db.commit()
    monkeypatch.setattr(worker, "deliver", original)
    assert run_once()
    with Session() as db:
        assert db.get(Outbox, "telemetry:" + payload["event_id"]).status == "DELIVERED"


def test_dead_letter_and_manual_replay(client, headers, monkeypatch):
    eq = device(client, headers["admin"], 6)
    with Session() as db:
        payload = sample(db.get(Equipment, eq["id"]), 2)
    post(
        client,
        "/telemetry/ingest",
        {"X-API-Key": "isolated-simulator-test-key"},
        payload,
    )
    original = worker.deliver

    def fail(*args):
        raise RuntimeError("injected repeated failure")

    monkeypatch.setattr(worker, "deliver", fail)
    for attempt in range(8):
        with Session() as db:
            event = db.get(Outbox, "telemetry:" + payload["event_id"])
            event.next_attempt_at = now() - timedelta(seconds=1)
            db.commit()
        assert run_once()
    with Session() as db:
        event = db.get(Outbox, "telemetry:" + payload["event_id"])
        assert event.status == "DEAD_LETTER" and event.attempts == 8
    assert (
        post(
            client,
            "/admin/outbox/telemetry:" + payload["event_id"] + "/replay",
            headers["student"],
        ).status_code
        == 403
    )
    assert (
        post(
            client,
            "/admin/outbox/telemetry:" + payload["event_id"] + "/replay",
            headers["admin"],
        ).status_code
        == 200
    )
    monkeypatch.setattr(worker, "deliver", original)
    assert run_once()
    with Session() as db:
        assert db.get(Outbox, "telemetry:" + payload["event_id"]).status == "DELIVERED"


def test_20_disjoint_reservations(client, headers):
    eq = device(client, headers["admin"], 7)
    h = headers["student"]

    def reserve(i):
        body = booking(eq, 2 + i % 2)
        start = (now() + timedelta(days=20 + i // 2)).replace(
            hour=2 + i % 2, minute=0, second=0, microsecond=0
        )
        body.update(
            start_at=start.isoformat(), end_at=(start + timedelta(hours=1)).isoformat()
        )
        return post(client, "/reservations", h, body, str(uuid4())).status_code

    with ThreadPoolExecutor(max_workers=20) as pool:
        codes = list(pool.map(reserve, range(20)))
    assert codes == [201] * 20, codes


def test_concurrent_stock_duplicate_key(client, headers):
    h = headers["admin"]
    part = get(client, "/inventory/parts", h)["data"][0]
    body = {
        "spare_part_id": part["id"],
        "kind": "RECEIPT",
        "quantity": 2,
        "note": "concurrent same key",
    }
    key = str(uuid4())
    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(
            pool.map(
                lambda _: post(client, "/inventory/transactions", h, body, key),
                range(10),
            )
        )
    assert all(r.status_code == 201 for r in responses)
    assert len({r.json()["id"] for r in responses}) == 1


def test_audit_and_private_telemetry(client, headers):
    from app.models import AuditLog

    with Session() as db:
        rows = list(db.scalars(select(AuditLog)))
        assert rows and all("password_hash" not in a.changes for a in rows)
    eq = device(client, headers["admin"], 6)
    latest = get(client, f"/equipment/{eq['id']}/telemetry/latest", headers["student"])
    assert "suggested_causes" not in latest and "findings" not in latest
    assert (
        get(client, "/dashboard/telemetry-trends", headers["admin"])["interval"]
        == "1 hour"
    )


def test_logout_revokes_token(client):
    h = auth(client, "student")
    assert post(client, "/auth/logout", h).status_code == 200
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401
