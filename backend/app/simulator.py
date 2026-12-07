import math
import os
import time
import logging
from uuid import uuid4
from datetime import datetime, timezone
import httpx
from sqlalchemy import select
from .db import Session, mongo
from .models import Equipment
from .config import SIMULATOR_API_KEY


def sample(eq, tick, anomaly=False):
    vibration = 9.5 if anomaly else 1.6 + 0.4 * math.sin(tick / 10)
    return {
        "event_id": str(uuid4()),
        "equipment_id": eq.id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "temperature": 88 if anomaly else 48 + 6 * math.sin(tick / 15),
        "power": eq.rated_power * (1.3 if anomaly else 0.5 + 0.08 * math.sin(tick / 9)),
        "vibration": vibration,
        "runtime_hours": 100 + tick / 720,
        "source": "SIMULATED",
        "sensor_readings": [
            {
                "sensor_code": code,
                "component": component,
                "metric": "vibration",
                "value": vibration * factor,
                "unit": "mm/s",
            }
            for code, component, factor in [
                ("motor", "Motor Drive", 1),
                ("gear_high", "Gearbox High Speed Shaft", 1.1),
                ("gear_low", "Gearbox Low Speed Shaft", 0.7),
            ]
        ],
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    tick = 0
    with httpx.Client(
        base_url=os.environ.get("API_BASE_URL", "http://localhost:8000/api/v1"),
        headers={"X-API-Key": SIMULATOR_API_KEY},
        timeout=15,
        trust_env=False,
    ) as client:
        while True:
            try:
                with Session() as db:
                    devices = list(
                        db.scalars(
                            select(Equipment).where(Equipment.status != "DISABLED")
                        )
                    )
                    batch = [
                        sample(
                            eq,
                            tick,
                            (
                                mongo.equipment_profiles.find_one(
                                    {"equipment_id": eq.id}
                                )
                                or {}
                            ).get("simulator_mode")
                            == "anomaly",
                        )
                        for eq in devices
                    ]
                if batch:
                    response = client.post("/telemetry/ingest", json=batch)
                    response.raise_for_status()
                    logging.info("SIMULATED batch %s", response.json())
                tick += 1
            except Exception:
                logging.exception("simulator_retry_next_cycle")
            time.sleep(5)
