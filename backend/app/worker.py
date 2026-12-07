"""At-least-once delivery. SQL row lock survives all side effects until commit."""

import logging
import json
import time
from datetime import timedelta
from sqlalchemy import select, func
from pymongo.errors import DuplicateKeyError
from .db import Session, mongo, cache, log, mongo_indexes, invalidate
from .models import *
from .rules import evaluate, DEFAULT_SENSORS


def deliver(db, event):
    p = event.payload
    if event.event_type == "EQUIPMENT_CREATED":
        mongo.equipment_profiles.update_one(
            {"equipment_id": p["equipment_id"]},
            {"$setOnInsert": {**p, "source": "SIMULATED", "simulator_mode": "normal"}},
            upsert=True,
        )
        return
    if event.event_type == "RULE_CONFIG":
        equipment = db.get(Equipment, p["equipment_id"])
        if not equipment:
            raise ValueError("Equipment not found")
        mongo.equipment_profiles.update_one(
            {"equipment_id": p["equipment_id"]},
            {"$set": {"equipment_id": equipment.id, **equipment.threshold_config}},
            upsert=True,
        )
        return
    if event.event_type == "TICKET_CLOSED":
        if p.get("alert_id"):
            mongo.alert_events.update_one(
                {"alert_id": p["alert_id"]},
                {"$set": {"status": "RESOLVED", "active": False, "resolved_at": now()}},
            )
        return
    if event.event_type != "TELEMETRY":
        raise ValueError("Unknown outbox event type")
    eq = db.scalar(
        select(Equipment).where(Equipment.id == p["equipment_id"]).with_for_update()
    )
    if not eq:
        raise ValueError("Equipment not found")
    timestamp = datetime.fromisoformat(p["timestamp"])
    result = evaluate(p, eq.rated_power, eq.threshold_config)
    previous = mongo.telemetry_events.find_one(
        {"equipment_id": eq.id, "timestamp": {"$lt": timestamp}},
        {"_id": 0},
        sort=[("timestamp", -1)],
    )
    history_context = {
        "equipment_status_before": eq.status,
        "historical_alert_count": mongo.alert_events.count_documents(
            {"equipment_id": eq.id, "created_at": {"$lt": timestamp}}
        ),
        "previous_temperature": previous.get("temperature") if previous else None,
        "previous_vibration": previous.get("vibration") if previous else None,
        "temperature_change": round(p["temperature"] - previous["temperature"], 2)
        if previous
        else None,
        "vibration_change": round(p["vibration"] - previous["vibration"], 3)
        if previous
        else None,
    }
    result["historical_context"] = history_context
    for cause in result["suggested_causes"]:
        cause["historical_context"] = history_context
    doc = {
        **p,
        **result,
        "timestamp": timestamp,
        "ingested_at": now(),
        "processing_status": "COMPLETE",
    }
    mongo.telemetry_events.update_one(
        {"event_id": p["event_id"]}, {"$setOnInsert": doc}, upsert=True
    )
    diagnostic = {
        **result,
        "diagnostic_id": p["event_id"],
        "equipment_id": eq.id,
        "generated_at": timestamp,
        "review_status": "PENDING",
    }
    mongo.diagnostic_events.update_one(
        {"diagnostic_id": p["event_id"]}, {"$setOnInsert": diagnostic}, upsert=True
    )
    current_event = not eq.last_telemetry_at or timestamp > eq.last_telemetry_at
    for finding in result["findings"]:
        dedup = f"{eq.id}:{finding['sensor_code']}:{finding['severity']}"
        existing = mongo.alert_events.find_one({"dedup_key": dedup, "active": True})
        alert_id = (
            existing["alert_id"]
            if existing
            else f"{p['event_id']}:{finding['sensor_code']}"
        )
        alert = {
            "alert_id": alert_id,
            "event_id": p["event_id"],
            "equipment_id": eq.id,
            **finding,
            "status": "OPEN",
            "active": True,
            "dedup_key": dedup,
            "created_at": timestamp,
            "rule_version": result["rule_version"],
            "sync_status": "PENDING",
        }
        try:
            mongo.alert_events.update_one(
                {"alert_id": alert_id}, {"$setOnInsert": alert}, upsert=True
            )
        except DuplicateKeyError:
            alert_id = mongo.alert_events.find_one(
                {"dedup_key": dedup, "active": True}
            )["alert_id"]
        ticket = db.scalar(select(Ticket).where(Ticket.source_alert_id == alert_id))
        if not ticket:
            ticket = Ticket(
                equipment_id=eq.id,
                source_alert_id=alert_id,
                title=f"{eq.name} · {finding['metric_name']}异常",
                description=f"SIMULATED | {finding['observed_value']} {finding['unit']} / 阈值 {finding['threshold_value']}",
                severity=finding["severity"],
                sla_due_at=now()
                + timedelta(hours=1 if finding["severity"] == "CRITICAL" else 24),
            )
            db.add(ticket)
            db.flush()
            db.add(
                TicketEvent(
                    ticket_id=ticket.id,
                    to_status="NEW",
                    note="规则告警自动创建 / SIMULATED",
                )
            )
        mongo.alert_events.update_one(
            {"alert_id": alert_id},
            {"$set": {"ticket_id": ticket.id, "sync_status": "SYNCED"}},
        )
    if current_event:
        eq.last_telemetry_at = timestamp
        eq.health_score = result["health_score"]
        open_tickets = db.scalar(
            select(func.count())
            .select_from(Ticket)
            .where(Ticket.equipment_id == eq.id, Ticket.status != "CLOSED")
        )
        if eq.status != "DISABLED":
            eq.status = "MAINTENANCE" if open_tickets else "AVAILABLE"
    invalidate()


def run_once():
    with Session() as db:
        event = db.scalar(
            select(Outbox)
            .where(
                Outbox.status.in_(["PENDING", "FAILED"]),
                Outbox.next_attempt_at <= now(),
            )
            .order_by(Outbox.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if not event:
            return False
        event.attempts += 1
        try:
            with db.begin_nested():
                deliver(db, event)
            event.status = "DELIVERED"
            event.delivered_at = now()
            event.last_error = None
        except Exception as exc:
            event.status = "DEAD_LETTER" if event.attempts >= 8 else "FAILED"
            event.last_error = f"{type(exc).__name__}: {exc}"[:2000]
            event.next_attempt_at = now() + timedelta(
                seconds=min(300, 2**event.attempts)
            )
            log.exception("outbox_delivery_failed event=%s", event.id)
        db.commit()
        if event.status == "DELIVERED" and event.event_type == "TELEMETRY":
            try:
                doc = mongo.telemetry_events.find_one(
                    {"equipment_id": event.aggregate_id},
                    {"_id": 0},
                    sort=[("timestamp", -1)],
                )
                cache.delete(f"equipment:{event.aggregate_id}:snapshot")
                cache.hset(
                    f"equipment:{event.aggregate_id}:snapshot",
                    mapping={
                        "document": json.dumps(doc, default=lambda v: v.isoformat()),
                        "health_score": doc["health_score"],
                        "timestamp": doc["timestamp"].isoformat(),
                        "source": "SIMULATED",
                    },
                )
                cache.expire(f"equipment:{event.aggregate_id}:snapshot", 120)
                cache.zadd("ranking:health", {event.aggregate_id: doc["health_score"]})
            except Exception as exc:
                log.warning("redis_snapshot_failed %s", type(exc).__name__)
        return True


def check_offline():
    with Session() as db:
        stale = db.scalars(
            select(Equipment)
            .where(
                Equipment.last_telemetry_at < now() - timedelta(minutes=5),
                Equipment.status.in_(["AVAILABLE", "IN_USE"]),
            )
            .with_for_update(skip_locked=True)
        ).all()
        for eq in stale:
            aid = f"offline:{eq.id}:{eq.last_telemetry_at.isoformat()}"
            mongo.alert_events.update_one(
                {"alert_id": aid},
                {
                    "$setOnInsert": {
                        "alert_id": aid,
                        "equipment_id": eq.id,
                        "severity": "WARNING",
                        "status": "OPEN",
                        "active": True,
                        "dedup_key": f"offline:{eq.id}",
                        "created_at": now(),
                        "metric_name": "offline",
                        "observed_value": (
                            now() - eq.last_telemetry_at
                        ).total_seconds(),
                        "threshold_value": 300,
                        "unit": "s",
                        "sync_status": "SYNCED",
                        "rule_version": "offline-v1",
                    }
                },
                upsert=True,
            )
            t = db.scalar(select(Ticket).where(Ticket.source_alert_id == aid))
            if not t:
                t = Ticket(
                    equipment_id=eq.id,
                    source_alert_id=aid,
                    title=f"{eq.name} · 设备离线",
                    severity="WARNING",
                )
                db.add(t)
                db.flush()
                db.add(
                    TicketEvent(
                        ticket_id=t.id, to_status="NEW", note="超过 5 分钟未接收遥测"
                    )
                )
            mongo.alert_events.update_one(
                {"alert_id": aid}, {"$set": {"ticket_id": t.id}}
            )
            eq.status = "OFFLINE"
        db.commit()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    mongo_indexes()
    last = 0
    while True:
        try:
            if not run_once():
                time.sleep(0.5)
            if time.monotonic() - last > 60:
                check_offline()
                last = time.monotonic()
        except Exception:
            log.exception("worker_loop_failed")
            time.sleep(2)
