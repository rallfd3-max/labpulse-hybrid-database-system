"""Idempotent teaching fixtures, no real hardware or identities."""

import os
import math
from datetime import timedelta
from copy import deepcopy
from sqlalchemy import select
from .db import Session, mongo, mongo_indexes
from .models import *
from .security import passwords
from .rules import DEFAULT_SENSORS, evaluate
from .services import stock_move
from .schemas import StockInput


def seed(history_count=10000):
    password = os.environ.get("DEMO_PASSWORD")
    if not password or len(password) < 10:
        raise RuntimeError(
            "Set DEMO_PASSWORD (10+ characters) for local teaching accounts"
        )
    mongo_indexes()
    with Session() as db:
        people = {}
        for name, display, role in [
            ("admin", "演示管理员", "ADMIN"),
            ("technician", "陈工 · 演示维修员", "TECHNICIAN"),
            ("student", "演示学生", "STUDENT"),
            ("technician2", "李工 · 电气维护", "TECHNICIAN"),
            ("technician3", "王工 · 仪器校准", "TECHNICIAN"),
        ]:
            user = db.scalar(select(User).where(User.username == name))
            if not user:
                user = User(
                    username=name,
                    email=f"{name}@labpulse.example",
                    display_name=display,
                    role=role,
                    password_hash=passwords.hash(password),
                )
                db.add(user)
                db.flush()
            people[name] = user
            if role == "TECHNICIAN" and not db.get(Technician, user.id):
                db.add(
                    Technician(
                        user_id=user.id,
                        specialties=[
                            "机械运维" if name == "technician" else "电气 / 校准"
                        ],
                        site_label="Engineering Campus",
                    )
                )
        labs = []
        for name, room in [
            ("智能制造实验室", "A-301"),
            ("材料分析实验室", "B-208"),
            ("电子测试实验室", "C-105"),
        ]:
            lab = db.scalar(select(Lab).where(Lab.name == name))
            if not lab:
                lab = Lab(
                    name=name,
                    building=room[0],
                    room=room,
                    description="DEMO 教学实验室",
                )
                db.add(lab)
                db.flush()
            labs.append(lab)
        names = [
            "空气压缩机",
            "数控加工中心",
            "高精度离心机",
            "激光切割机",
            "环境试验箱",
            "数字示波器",
            "真空泵",
            "振动试验台",
            "光谱分析仪",
            "工业机械臂",
        ]
        equipment = []
        for i, name in enumerate(names):
            eq = db.scalar(
                select(Equipment).where(Equipment.asset_code == f"LP-{i + 1:04}")
            )
            if not eq:
                eq = Equipment(
                    name=name,
                    asset_code=f"LP-{i + 1:04}",
                    lab_id=labs[i % 3].id,
                    model=f"EDU-{100 + i}",
                    manufacturer="DEMO Engineering",
                    rated_power=1000,
                    category="教学模拟设备",
                )
                db.add(eq)
                db.flush()
            if not eq.serial_number:
                eq.serial_number = f"DEMO-SN-{i + 1:04}"
            equipment.append(eq)
            mongo.equipment_profiles.update_one(
                {"equipment_id": eq.id},
                {
                    "$setOnInsert": {
                        "equipment_id": eq.id,
                        "sensors": deepcopy(DEFAULT_SENSORS),
                        "simulator_mode": "normal",
                        "source": "SIMULATED",
                    }
                },
                upsert=True,
            )
        for sku, name, quantity in [
            ("BRG-6205", "精密轴承 6205", 24),
            ("FLT-A20", "压缩机空气滤芯", 3),
            ("SNS-T100", "温度传感器", 12),
            ("BLT-V08", "传动皮带", 4),
        ]:
            part = db.scalar(select(Part).where(Part.sku == sku))
            if not part:
                part = Part(sku=sku, name=name, minimum_stock=5)
                db.add(part)
                db.flush()
                db.add(Stock(spare_part_id=part.id))
                db.flush()
                stock_move(
                    db,
                    people["admin"],
                    StockInput(
                        spare_part_id=part.id,
                        kind="RECEIPT",
                        quantity=quantity,
                        note="DEMO 初始入库",
                    ),
                    f"seed:{sku}",
                )
        db.commit()
        base = now().replace(second=0, microsecond=0)
        docs = []
        for n in range(history_count):
            i = n % 10
            eq = equipment[i]
            tick = n // 10
            event_id = f"seed-v1-{n}"
            temperature = 48 + 8 * math.sin(tick / 32 + i)
            vibration = 1.4 + 0.5 * math.sin(tick / 15 + i)
            readings = [
                {
                    "sensor_code": code,
                    "component": component,
                    "metric": "vibration",
                    "value": round(vibration * factor, 3),
                    "unit": "mm/s",
                }
                for code, component, factor in [
                    ("motor", "Motor Drive", 1),
                    ("gear_high", "Gearbox High Speed Shaft", 1.15),
                    ("gear_low", "Gearbox Low Speed Shaft", 0.7),
                ]
            ]
            p = {
                "event_id": event_id,
                "equipment_id": eq.id,
                "timestamp": base - timedelta(minutes=(history_count // 10) - tick),
                "temperature": round(temperature, 2),
                "power": round(600 + 100 * math.sin(tick / 20 + i), 2),
                "vibration": round(vibration, 3),
                "runtime_hours": 100 + tick / 60,
                "source": "SIMULATED",
                "sensor_readings": readings,
            }
            doc = {
                **p,
                **evaluate(p, eq.rated_power),
                "ingested_at": now(),
                "processing_status": "COMPLETE",
            }
            from pymongo import UpdateOne

            docs.append(
                UpdateOne({"event_id": event_id}, {"$setOnInsert": doc}, upsert=True)
            )
            if len(docs) >= 1000:
                mongo.telemetry_events.bulk_write(docs, ordered=False)
                docs = []
            if n >= history_count - 10 and not eq.last_telemetry_at:
                eq.last_telemetry_at = p["timestamp"]
                eq.health_score = doc["health_score"]
                mongo.diagnostic_events.update_one(
                    {"diagnostic_id": event_id},
                    {
                        "$setOnInsert": {
                            **doc,
                            "diagnostic_id": event_id,
                            "generated_at": p["timestamp"],
                            "review_status": "PENDING",
                        }
                    },
                    upsert=True,
                )
        if docs:
            mongo.telemetry_events.bulk_write(docs, ordered=False)
        db.commit()
        print(
            f"Seed complete: {len(equipment)} SIMULATED devices; Mongo telemetry={mongo.telemetry_events.count_documents({})}; demo passwords supplied via environment"
        )


if __name__ == "__main__":
    seed()
