"""Public, non-secret deployment evidence export."""

import json
from pathlib import Path
from sqlalchemy import text, select, func
from .db import Session, mongo
from .models import Equipment, Ticket, Outbox, StockTransaction, AuditLog, now


def export():
    with Session() as db:
        result = {
            "generated_at": now().isoformat(),
            "postgres_version": db.scalar(text("SELECT version()")),
            "migration": db.scalar(text("SELECT version_num FROM alembic_version")),
            "equipment_count": db.scalar(select(func.count()).select_from(Equipment)),
            "work_order_count": db.scalar(select(func.count()).select_from(Ticket)),
            "stock_ledger_count": db.scalar(
                select(func.count()).select_from(StockTransaction)
            ),
            "audit_count": db.scalar(select(func.count()).select_from(AuditLog)),
            "outbox_statuses": dict(
                db.execute(
                    select(Outbox.status, func.count()).group_by(Outbox.status)
                ).all()
            ),
            "reservation_constraint": db.scalar(
                text(
                    "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname='reservations_no_overlap'"
                )
            ),
        }
    result["mongo_version"] = mongo.command("buildInfo")["version"]
    result["telemetry_count"] = mongo.telemetry_events.count_documents({})
    result["telemetry_sources"] = list(
        mongo.telemetry_events.aggregate(
            [{"$group": {"_id": "$source", "count": {"$sum": 1}}}]
        )
    )
    result["mongo_indexes"] = {
        name: mongo[name].index_information()
        for name in [
            "telemetry_events",
            "equipment_profiles",
            "alert_events",
            "diagnostic_events",
        ]
    }
    result["simulated_seed_devices"] = len(
        mongo.telemetry_events.distinct(
            "equipment_id", {"event_id": {"$regex": "^seed-v1-"}}
        )
    )
    path = Path("/tmp/system-snapshot.json")
    path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8"
    )
    print(
        json.dumps(
            {k: v for k, v in result.items() if k != "mongo_indexes"},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    export()
