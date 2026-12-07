"""Read endpoints and compatibility actions for the published API contract."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from .db import session, mongo, cache
from .models import *
from .schemas import Transition, ProfileEdit, UserCreate, UserEdit
from .schemas import TechnicianEdit, BookingMove
from .security import current, staff, admin
from .services import get, ticket_access, transition
from .main import encode, page_result, dashboard, operations, ticket_transition, P

router = APIRouter(prefix=P)


@router.patch("/reservations/{id}")
def move_reservation(
    id: str, body: BookingMove, u=Depends(current), db=Depends(session)
):
    from .reservation_service import validate_booking

    eq = db.scalar(
        select(Equipment).where(Equipment.id == body.equipment_id).with_for_update()
    )
    if not eq:
        raise HTTPException(404, "设备不存在")
    obj = db.scalar(select(Reservation).where(Reservation.id == id).with_for_update())
    if not obj:
        raise HTTPException(404, "预约不存在")
    if u.role != "ADMIN" and (u.role != "STUDENT" or obj.user_id != u.id):
        raise HTTPException(403, "只能调整本人的预约")
    if obj.equipment_id != eq.id:
        raise HTTPException(422, "改期不能更换设备")
    if obj.version != body.expected_version:
        raise HTTPException(409, "预约已被更新，请刷新后重试")
    if obj.status not in ("PENDING", "APPROVED") or obj.start_at <= now():
        raise HTTPException(409, "只能调整尚未开始的有效预约")
    validate_booking(db, eq, body, u)
    obj.start_at = body.start_at
    obj.end_at = body.end_at
    obj.purpose = body.purpose
    obj.version += 1
    if u.role == "STUDENT":
        obj.status = "PENDING"
    db.commit()
    from .db import invalidate

    invalidate()
    return encode(obj)


@router.patch("/maintenance/technicians/{id}")
def edit_technician(
    id: str, body: TechnicianEdit, u=Depends(admin), db=Depends(session)
):
    profile = get(db, Technician, id)
    for k, v in body.model_dump().items():
        setattr(profile, k, v)
    db.commit()
    return encode(profile)


@router.get("/users/{id}")
def user_detail(id: str, u=Depends(current), db=Depends(session)):
    if u.id != id and u.role != "ADMIN":
        raise HTTPException(403, "Only own profile is accessible")
    return encode(get(db, User, id))


@router.patch("/users/{id}")
def user_update(id: str, body: UserEdit, u=Depends(current), db=Depends(session)):
    if u.id != id and u.role != "ADMIN":
        raise HTTPException(403, "Only own profile may be modified")
    obj = get(db, User, id)
    changes = body.model_dump(exclude_none=True)
    if u.role != "ADMIN" and set(changes) - {"display_name"}:
        raise HTTPException(403, "Only display name may be changed")
    if id == u.id and (
        changes.get("role", u.role) != u.role or changes.get("is_active") is False
    ):
        raise HTTPException(
            409, "Cannot downgrade or disable own administrative account"
        )
    if (
        changes.get("role", obj.role) != "TECHNICIAN"
        and obj.role == "TECHNICIAN"
        and db.scalar(
            select(func.count())
            .select_from(Ticket)
            .where(Ticket.assignee_id == id, Ticket.status != "CLOSED")
        )
    ):
        raise HTTPException(409, "Reassign active maintenance tickets first")
    if (
        changes.get("role", obj.role) != obj.role
        or changes.get("is_active", obj.is_active) != obj.is_active
    ):
        obj.token_version += 1
    for k, v in changes.items():
        setattr(obj, k, v)
    if obj.role == "TECHNICIAN" and not db.get(Technician, id):
        db.add(Technician(user_id=id, specialties=["General maintenance"]))
    db.commit()
    return encode(obj)


@router.get("/labs/{id}")
def lab_detail(id: str, u=Depends(current), db=Depends(session)):
    return encode(get(db, Lab, id))


@router.get("/reservations/{id}")
def reservation_detail(id: str, u=Depends(current), db=Depends(session)):
    r = get(db, Reservation, id)
    if u.id != r.user_id and u.role != "ADMIN":
        raise HTTPException(403, "Reservation not owned")
    return encode(r)


@router.get("/alerts/{id}")
def alert_detail(id: str, u=Depends(staff)):
    a = mongo.alert_events.find_one({"alert_id": id}, {"_id": 0})
    if not a:
        raise HTTPException(404, "Alert not found")
    return a


@router.get("/maintenance/tickets/{id}/history")
def ticket_history(id: str, u=Depends(staff), db=Depends(session)):
    ticket_access(u, get(db, Ticket, id))
    return page_result(
        list(
            db.scalars(
                select(TicketEvent)
                .where(TicketEvent.ticket_id == id)
                .order_by(TicketEvent.created_at)
            )
        )
    )


@router.post("/maintenance/tickets/{id}/{action}")
def ticket_action(
    id: str, action: str, body: Transition, u=Depends(staff), db=Depends(session)
):
    targets = {
        "assign": "ASSIGNED",
        "start": "IN_PROGRESS",
        "resolve": "RESOLVED",
        "close": "CLOSED",
    }
    if action not in targets:
        raise HTTPException(404, "Unknown ticket action")
    if targets[action] != body.target_status:
        raise HTTPException(422, "target_status does not match action")
    return ticket_transition(id, body, u, db)


@router.get("/maintenance/technicians/{id}/activity")
def technician_activity(id: str, u=Depends(staff), db=Depends(session)):
    get(db, Technician, id)
    return page_result(
        list(
            db.scalars(
                select(TicketEvent)
                .join(Ticket)
                .where(Ticket.assignee_id == id)
                .order_by(TicketEvent.created_at.desc())
                .limit(100)
            )
        )
    )


@router.get("/inventory/parts/{id}")
def part_detail(id: str, u=Depends(staff), db=Depends(session)):
    return {**encode(get(db, Part, id)), **encode(get(db, Stock, id))}


@router.delete("/inventory/parts/{id}")
def disable_part(id: str, u=Depends(admin), db=Depends(session)):
    part = get(db, Part, id)
    stock = get(db, Stock, id)
    if stock.reserved_quantity:
        raise HTTPException(409, "Release reserved stock before disabling part")
    part.active = False
    db.commit()
    return encode(part)


@router.get("/inventory/low-stock")
def low_stock(u=Depends(staff), db=Depends(session)):
    rows = db.execute(
        select(Part, Stock)
        .join(Stock)
        .where(
            Part.active == True,
            Stock.quantity_on_hand - Stock.reserved_quantity < Part.minimum_stock,
        )
    ).all()
    return page_result([{**encode(p), **encode(s)} for p, s in rows])


@router.get("/dashboard/telemetry-trends")
def dashboard_trends(range: str = "24h", u=Depends(current)):
    days = {"24h": 1, "7d": 7, "30d": 30}.get(range)
    if not days:
        raise HTTPException(422, "range must be 24h, 7d or 30d")
    from datetime import timedelta

    rows = list(
        mongo.telemetry_events.aggregate(
            [
                {"$match": {"timestamp": {"$gte": now() - timedelta(days=days)}}},
                {
                    "$group": {
                        "_id": {
                            "$dateToString": {
                                "format": "%Y-%m-%dT%H:00Z",
                                "date": "$timestamp",
                            }
                        },
                        "temperature": {"$avg": "$temperature"},
                        "count": {"$sum": 1},
                    }
                },
                {"$sort": {"_id": 1}},
            ]
        )
    )
    return {
        "data": [
            {
                "timestamp": r["_id"],
                "temperature": r["temperature"],
                "count": r["count"],
            }
            for r in rows
        ],
        "interval": "1 hour",
        "source": "SIMULATED",
    }


@router.get("/dashboard/status-distribution")
def distribution(u=Depends(current), db=Depends(session)):
    return {"data": dashboard(u, db)["distribution"]}


@router.get("/dashboard/rankings/health")
def health_ranking(u=Depends(current), db=Depends(session)):
    return {"data": dashboard(u, db)["health_ranking"]}


@router.get("/dashboard/rankings/utilization")
def utilization(u=Depends(admin), db=Depends(session)):
    return {"data": dashboard(u, db)["utilization_ranking"]}
