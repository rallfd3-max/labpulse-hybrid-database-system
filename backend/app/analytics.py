"""Business intelligence from persisted facts; no synthetic frontend metrics."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from .db import session, mongo
from .models import Equipment, Lab, Reservation, Ticket, Stock, Part, now
from .security import admin

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])
TZ = ZoneInfo("Asia/Shanghai")
VALID = {"APPROVED", "ACTIVE", "COMPLETED"}


def overlap_hours(a, b, start, end):
    return max(0, (min(b, end) - max(a, start)).total_seconds() / 3600)


def capacity(eq, lab, start, end):
    # Current opening-hours policy applied consistently to both comparison periods.
    hours = lab.opening_hours
    tz = ZoneInfo(hours.get("timezone", "Asia/Shanghai"))
    day = start.astimezone(tz).date()
    last = end.astimezone(tz).date()
    total = 0
    while day <= last:
        a = datetime.fromisoformat(f"{day}T{hours['start']}").replace(tzinfo=tz)
        b = datetime.fromisoformat(f"{day}T{hours['end']}").replace(tzinfo=tz)
        total += overlap_hours(a, b, start, end)
        day += timedelta(days=1)
    return total


def summarize(bookings, equipment, labs, start, end):
    selected = [r for r in bookings if r.start_at < end and r.end_at > start]
    booked = sum(
        overlap_hours(r.start_at, r.end_at, start, end)
        for r in selected
        if r.status in VALID
    )
    available = sum(capacity(e, labs[e.lab_id], start, end) for e in equipment)
    return {
        "reservations": len(selected),
        "completed": sum(r.status == "COMPLETED" for r in selected),
        "booked_hours": round(booked, 2),
        "capacity_hours": round(available, 2),
        "utilization": round(100 * booked / available, 2) if available else None,
        "active_students": len({r.user_id for r in selected}),
        "demo_reservations": sum(r.source == "DEMO" for r in selected),
    }


@router.get("/overview")
def overview(
    range: str = "30d",
    lab_id: str | None = None,
    include_test: bool = False,
    u=Depends(admin),
    db=Depends(session),
):
    days = {"7d": 7, "30d": 30, "90d": 90}.get(range)
    if not days:
        raise HTTPException(422, "时间范围须为 7d、30d 或 90d")
    end = now()
    start = end - timedelta(days=days)
    previous = start - timedelta(days=days)
    labs = {l.id: l for l in db.scalars(select(Lab))}
    if lab_id and lab_id not in labs:
        raise HTTPException(404, "实验室不存在")
    stmt = select(Equipment)
    if lab_id:
        stmt = stmt.where(Equipment.lab_id == lab_id)
    all_equipment = list(db.scalars(stmt))
    equipment = [
        e
        for e in all_equipment
        if include_test or not e.asset_code.startswith(("E2E-", "UI-"))
    ]
    ids = [e.id for e in equipment]
    by_id = {e.id: e for e in equipment}
    bookings = list(
        db.scalars(
            select(Reservation).where(
                Reservation.equipment_id.in_(ids),
                Reservation.start_at < end,
                Reservation.end_at > previous,
            )
        )
    )
    current = summarize(bookings, equipment, labs, start, end)
    prior = summarize(bookings, equipment, labs, previous, start)
    current["equipment"] = len(equipment)
    current["student_equipment"] = sum(e.student_access for e in equipment)
    deltas = {
        k: round(current[k] - prior[k], 2)
        for k in ["booked_hours", "reservations", "completed"]
    }
    deltas["utilization"] = (
        round(current["utilization"] - prior["utilization"], 2)
        if current["utilization"] is not None and prior["utilization"] is not None
        else None
    )
    selected = [r for r in bookings if r.start_at < end and r.end_at > start]
    daily = {}
    d = start.astimezone(TZ).date()
    while d <= end.astimezone(TZ).date():
        daily[str(d)] = {
            "date": str(d),
            "booked_hours": 0,
            "reservations": 0,
            "completed": 0,
        }
        d += timedelta(days=1)
    heat = defaultdict(float)
    ranking = defaultdict(lambda: {"hours": 0, "count": 0})
    status_counts = defaultdict(int)
    for r in selected:
        status_counts[r.status] += 1
        key = str(max(r.start_at, start).astimezone(TZ).date())
        if key in daily:
            daily[key]["reservations"] += 1
            daily[key]["completed"] += int(r.status == "COMPLETED")
        if r.status not in VALID:
            continue
        hours = overlap_hours(r.start_at, r.end_at, start, end)
        ranking[r.equipment_id]["hours"] += hours
        ranking[r.equipment_id]["count"] += 1
        a = max(start, r.start_at)
        b = min(end, r.end_at)
        while a < b:
            local = a.astimezone(TZ)
            bound = local.replace(minute=0, second=0, microsecond=0) + timedelta(
                hours=1
            )
            segment = min(b, bound)
            h = (segment - a).total_seconds() / 3600
            heat[(local.weekday(), local.hour)] += h
            key = str(local.date())
            if key in daily:
                daily[key]["booked_hours"] += h
            a = segment
    ranked = [
        {
            "id": e.id,
            "name": e.name,
            "asset_code": e.asset_code,
            "category": e.category,
            "lab": labs[e.lab_id].name,
            "booked_hours": round(ranking[e.id]["hours"], 2),
            "reservations": ranking[e.id]["count"],
            "health_score": e.health_score,
            "student_access": e.student_access,
            "status": e.status,
        }
        for e in equipment
    ]
    ranked.sort(key=lambda x: x["booked_hours"], reverse=True)
    lab_rows = []
    for lid, lab in labs.items():
        group = [e for e in equipment if e.lab_id == lid]
        if not group:
            continue
        s = summarize(
            [r for r in bookings if r.equipment_id in {e.id for e in group}],
            group,
            labs,
            start,
            end,
        )
        lab_rows.append({"id": lid, "name": lab.name, "equipment": len(group), **s})
    health = defaultdict(int)
    for e in equipment:
        level = (
            "暂无遥测"
            if e.health_score is None
            else "优秀 ≥90"
            if e.health_score >= 90
            else "良好 75–89"
            if e.health_score >= 75
            else "关注 60–74"
            if e.health_score >= 60
            else "异常 40–59"
            if e.health_score >= 40
            else "危险 <40"
        )
        health[level] += 1
    events = list(
        mongo.alert_events.aggregate(
            [
                {
                    "$match": {
                        "equipment_id": {"$in": ids},
                        "created_at": {"$gte": start, "$lte": end},
                    }
                },
                {
                    "$group": {
                        "_id": {
                            "date": {
                                "$dateToString": {
                                    "format": "%Y-%m-%d",
                                    "date": "$created_at",
                                    "timezone": "Asia/Shanghai",
                                }
                            },
                            "severity": "$severity",
                        },
                        "count": {"$sum": 1},
                    }
                },
            ]
        )
    )
    alarms = {d: {"date": d, "WARNING": 0, "CRITICAL": 0} for d in daily}
    for a in events:
        key = a["_id"]["date"]
        if key in alarms:
            alarms[key][a["_id"]["severity"]] = a["count"]
    open_alerts = mongo.alert_events.count_documents(
        {"equipment_id": {"$in": ids}, "active": True}
    )
    jobs = list(
        db.scalars(
            select(Ticket).where(
                Ticket.equipment_id.in_(ids),
                Ticket.created_at >= start,
                Ticket.created_at <= end,
            )
        )
    )
    responses = [
        (t.first_response_at - t.created_at).total_seconds() / 60
        for t in jobs
        if t.first_response_at
    ]
    repairs = [
        (t.resolved_at - t.first_response_at).total_seconds() / 3600
        for t in jobs
        if t.resolved_at and t.first_response_at
    ]
    job_trend = {d: {"date": d, "created": 0, "resolved": 0} for d in daily}
    for t in jobs:
        k = str(t.created_at.astimezone(TZ).date())
        if k in job_trend:
            job_trend[k]["created"] += 1
        if t.resolved_at:
            k = str(t.resolved_at.astimezone(TZ).date())
            if k in job_trend:
                job_trend[k]["resolved"] += 1
    telemetry = list(
        mongo.telemetry_events.aggregate(
            [
                {
                    "$match": {
                        "equipment_id": {"$in": ids},
                        "timestamp": {"$gte": start, "$lte": end},
                    }
                },
                {
                    "$group": {
                        "_id": {
                            "$dateToString": {
                                "format": "%Y-%m-%d",
                                "date": "$timestamp",
                                "timezone": "Asia/Shanghai",
                            }
                        },
                        "samples": {"$sum": 1},
                        "temperature": {"$avg": "$temperature"},
                        "health_score": {"$avg": "$health_score"},
                    }
                },
                {"$sort": {"_id": 1}},
            ]
        )
    )
    previous_sample = {}
    energy = 0
    coverage = 0
    gaps = 0
    sampled = 0
    energy_daily = defaultdict(float)
    limit = 200000
    for reading in (
        mongo.telemetry_events.find(
            {"equipment_id": {"$in": ids}, "timestamp": {"$gte": start, "$lte": end}},
            {"_id": 0, "equipment_id": 1, "timestamp": 1, "power": 1},
        )
        .sort([("equipment_id", 1), ("timestamp", 1)])
        .limit(limit + 1)
    ):
        sampled += 1
        if sampled > limit:
            break
        prior_sample = previous_sample.get(reading["equipment_id"])
        if prior_sample:
            seconds = (reading["timestamp"] - prior_sample["timestamp"]).total_seconds()
            if 0 < seconds <= 300:
                amount = (
                    (reading["power"] + prior_sample["power"]) / 2 * seconds / 3600000
                )
                energy += amount
                coverage += seconds
                energy_daily[str(reading["timestamp"].astimezone(TZ).date())] += amount
            elif seconds > 300:
                gaps += 1
        previous_sample[reading["equipment_id"]] = reading
    low = [
        {
            "name": p.name,
            "available": s.quantity_on_hand - s.reserved_quantity,
            "minimum": p.minimum_stock,
        }
        for p, s in db.execute(
            select(Part, Stock)
            .join(Stock)
            .where(
                Part.active == True,
                Stock.quantity_on_hand - Stock.reserved_quantity < Part.minimum_stock,
            )
        )
    ]
    return {
        "range": range,
        "from": start,
        "to": end,
        "timezone": "Asia/Shanghai",
        "generated_at": end,
        "summary": {
            **current,
            "open_alerts": open_alerts,
            "alert_events": sum(a["count"] for a in events),
            "work_orders": len(jobs),
            "resolved_orders": sum(t.status in ("RESOLVED", "CLOSED") for t in jobs),
            "mean_response_minutes": round(sum(responses) / len(responses), 2)
            if responses
            else None,
            "mean_repair_hours": round(sum(repairs) / len(repairs), 2)
            if repairs
            else None,
        },
        "previous": prior,
        "deltas": deltas,
        "reservation_trend": [
            {**v, "booked_hours": round(v["booked_hours"], 2)} for v in daily.values()
        ],
        "heatmap": [
            [hour, day, round(value, 2)] for (day, hour), value in heat.items()
        ],
        "reservation_status": [
            {"name": k, "value": v} for k, v in status_counts.items()
        ],
        "lab_comparison": lab_rows,
        "equipment_ranking": ranked,
        "health_distribution": [{"name": k, "value": v} for k, v in health.items()],
        "alarm_trend": list(alarms.values()),
        "maintenance_trend": list(job_trend.values()),
        "telemetry_trend": [
            {
                "date": t["_id"],
                "samples": t["samples"],
                "temperature": round(t["temperature"], 2),
                "health_score": round(t["health_score"], 2),
            }
            for t in telemetry
        ],
        "energy": {
            "estimated_kwh": round(energy, 3) if sampled <= limit else None,
            "coverage_device_hours": round(coverage / 3600, 2),
            "excluded_gaps": gaps,
            "truncated": sampled > limit,
            "trend": [
                {"date": k, "kwh": round(v, 3)} for k, v in sorted(energy_daily.items())
            ]
            if sampled <= limit
            else [],
        },
        "insights": {
            "idle_equipment": sum(r["booked_hours"] == 0 for r in ranked),
            "top_asset": ranked[0] if ranked and ranked[0]["booked_hours"] else None,
            "low_stock": low,
            "excluded_test_assets": len(all_equipment) - len(equipment),
        },
        "methodology": [
            "预约使用率=范围内已批准/进行中/完成预约小时 ÷ 当前设备按当前实验室开放时间计算的可开放小时；按同一口径比较前一等长周期。",
            "统计按北京时间分日；未来预约不计入历史使用率。健康与开放告警为当前快照，维修统计为范围内创建工单队列。",
            "能耗按相邻功率读数梯形积分，间隔超过5分钟视为缺口不计；为 SIMULATED 教学遥测估算，不是电费计量。",
            "DEMO 预约为明确标识的教学样本；USER 为实际用户操作。自动化测试资产默认排除，可显式包含。",
        ],
    }
