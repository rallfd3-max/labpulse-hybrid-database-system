import json
import logging
import secrets
import time
from contextlib import asynccontextmanager
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Depends, HTTPException, Header, Query, Request
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select, func, or_, text, case
from sqlalchemy.exc import IntegrityError, OperationalError
from pymongo.errors import PyMongoError
from redis.exceptions import RedisError
from .db import (
    Session,
    session,
    engine,
    mongo,
    cache,
    invalidate,
    mongo_indexes,
    log,
    reservation_lock,
)
from .models import *
from .schemas import *
from .security import current, admin, staff, passwords, token
from .config import SIMULATOR_API_KEY
from .services import get, transition, stock_move, ticket_access
from .rules import DEFAULT_SENSORS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(app):
    mongo_indexes()
    yield


app = FastAPI(title="LabPulse API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
P = "/api/v1"


def encode(obj):
    if isinstance(obj, list):
        return [encode(x) for x in obj]
    if hasattr(obj, "__table__"):
        return {
            c.name: jsonable_encoder(getattr(obj, c.name))
            for c in obj.__table__.columns
            if c.name != "password_hash"
        }
    if isinstance(obj, dict):
        return jsonable_encoder({k: v for k, v in obj.items() if k != "_id"})
    return jsonable_encoder(obj)


def page_result(rows, page=1, page_size=20, total=None):
    return {
        "data": encode(rows),
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total if total is not None else len(rows),
        },
    }


def paginate(db, stmt, page, page_size):
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    return page_result(
        list(db.scalars(stmt.offset((page - 1) * page_size).limit(page_size))),
        page,
        page_size,
        total,
    )


def commit(db, obj):
    db.commit()
    invalidate()
    return encode(obj)


@app.middleware("http")
async def request_log(request, call_next):
    request.state.request_id = uid()
    start = time.monotonic()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    log.info(
        json.dumps(
            {
                "request_id": request.state.request_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "ms": round((time.monotonic() - start) * 1000, 2),
            }
        )
    )
    return response


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": f"HTTP_{exc.status_code}",
                "message": str(exc.detail),
                "details": {},
            },
            "request_id": request.state.request_id,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "输入不合法",
                "details": jsonable_encoder(
                    exc.errors(), custom_encoder={ValueError: str}
                ),
            },
            "request_id": request.state.request_id,
        },
    )


@app.exception_handler(IntegrityError)
async def integrity_error(request, exc):
    reservation_conflict = getattr(exc.orig, "sqlstate", None) == "23P01"
    return JSONResponse(
        status_code=409,
        content={
            "error": {
                "code": "RESERVATION_CONFLICT" if reservation_conflict else "CONFLICT",
                "message": "该时段已被占用，请选择其他时间。原预约保持不变。"
                if reservation_conflict
                else "数据冲突：唯一键或业务约束不满足",
                "details": {},
            },
            "request_id": request.state.request_id,
        },
    )


@app.exception_handler(OperationalError)
@app.exception_handler(PyMongoError)
async def dependency_error(request, exc):
    log.error("dependency_unavailable %s", type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={
            "error": {
                "code": "DEPENDENCY_UNAVAILABLE",
                "message": "数据库暂不可用，请稍后重试",
                "details": {},
            },
            "request_id": request.state.request_id,
        },
    )


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    log.exception("unhandled_request_error request_id=%s", request.state.request_id)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "操作失败，请凭请求编号查询日志",
                "details": {},
            },
            "request_id": request.state.request_id,
        },
    )


@app.get(P + "/health")
def health():
    return {"status": "alive"}


@app.get(P + "/ready")
def ready():
    result = {}
    for name, fn in [
        ("postgres", lambda: engine.connect()),
        ("mongo", lambda: mongo.command("ping")),
        ("redis", lambda: cache.ping()),
    ]:
        try:
            value = fn()
            if name == "postgres":
                value.execute(text("SELECT 1"))
                value.close()
            result[name] = "UP"
        except Exception:
            result[name] = "DOWN"
    return JSONResponse(
        status_code=200 if all(v == "UP" for v in result.values()) else 503,
        content=result,
    )


@app.post(P + "/auth/login")
def login(body: Login, request: Request, db=Depends(session)):
    try:
        key = f"rate-limit:login:{request.client.host}:{int(time.time()) // 60}"
        count = cache.incr(key)
        cache.expire(key, 65)
        if count > 60:
            raise HTTPException(429, "Too many login attempts")
    except RedisError:
        log.warning("login_rate_limit_degraded")
    u = db.scalar(
        select(User).where(
            or_(User.username == body.username, User.email == body.username)
        )
    )
    if not u or not u.is_active or not passwords.verify(body.password, u.password_hash):
        raise HTTPException(401, "用户名或密码错误")
    return {"access_token": token(u), "token_type": "bearer", "user": encode(u)}


@app.post(P + "/auth/logout")
def logout(u=Depends(current), db=Depends(session)):
    u = db.get(User, u.id)
    u.token_version += 1
    db.commit()
    return {"status": "logged_out"}


@app.get(P + "/auth/me")
def me(u=Depends(current)):
    return encode(u)


@app.patch(P + "/auth/me")
def profile(body: ProfileEdit, u=Depends(current), db=Depends(session)):
    obj = db.get(User, u.id)
    obj.display_name = body.display_name
    return commit(db, obj)


@app.get(P + "/users")
def users(
    q: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    u=Depends(admin),
    db=Depends(session),
):
    return paginate(
        db,
        select(User)
        .where(
            or_(
                User.username.ilike(f"%{q}%"),
                User.email.ilike(f"%{q}%"),
                User.display_name.ilike(f"%{q}%"),
            )
        )
        .order_by(User.created_at.desc()),
        page,
        page_size,
    )


@app.post(P + "/users", status_code=201)
def create_user(body: UserCreate, u=Depends(admin), db=Depends(session)):
    values = body.model_dump(exclude={"password"})
    obj = User(**values, password_hash=passwords.hash(body.password))
    db.add(obj)
    db.flush()
    if obj.role == "TECHNICIAN":
        db.add(Technician(user_id=obj.id, specialties=["General maintenance"]))
    return commit(db, obj)


@app.delete(P + "/users/{id}")
def delete_user(id: str, u=Depends(admin), db=Depends(session)):
    if id == u.id:
        raise HTTPException(409, "Cannot disable own administrator account")
    obj = get(db, User, id)
    obj.is_active = False
    obj.token_version += 1
    return commit(db, obj)


@app.get(P + "/labs")
def labs(u=Depends(current), db=Depends(session)):
    return page_result(list(db.scalars(select(Lab).order_by(Lab.name))))


@app.post(P + "/labs", status_code=201)
def create_lab(body: LabInput, u=Depends(admin), db=Depends(session)):
    obj = Lab(**body.model_dump())
    db.add(obj)
    return commit(db, obj)


@app.patch(P + "/labs/{id}")
def update_lab(id: str, body: LabInput, u=Depends(admin), db=Depends(session)):
    obj = get(db, Lab, id)
    for k, v in body.model_dump().items():
        setattr(obj, k, v)
    return commit(db, obj)


@app.delete(P + "/labs/{id}")
def delete_lab(id: str, u=Depends(admin), db=Depends(session)):
    obj = get(db, Lab, id)
    if db.scalar(
        select(func.count())
        .select_from(Equipment)
        .where(Equipment.lab_id == id, Equipment.status != "DISABLED")
    ):
        raise HTTPException(409, "Disable or relocate active equipment first")
    obj.is_active = False
    return commit(db, obj)


@app.get(P + "/equipment")
def equipment(
    q: str = "",
    lab_id: str | None = None,
    status: str | None = None,
    min_health: float = 0,
    category: str | None = None,
    bookable: bool = False,
    student_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    u=Depends(current),
    db=Depends(session),
):
    stmt = select(Equipment).where(
        or_(
            Equipment.name.ilike(f"%{q}%"),
            Equipment.asset_code.ilike(f"%{q}%"),
            Equipment.category.ilike(f"%{q}%"),
        )
    )
    if u.role == "STUDENT" or student_only:
        stmt = stmt.where(Equipment.student_access == True)
    if category:
        stmt = stmt.where(Equipment.category == category)
    if bookable:
        stmt = stmt.join(Lab).where(
            Lab.is_active == True, Equipment.status.in_(["AVAILABLE", "IN_USE"])
        )
    if lab_id:
        stmt = stmt.where(Equipment.lab_id == lab_id)
    if status:
        stmt = stmt.where(Equipment.status == status)
    if min_health:
        stmt = stmt.where(Equipment.health_score >= min_health)
    return paginate(
        db,
        stmt.order_by(
            case((Equipment.asset_code.like("EDU-%"), 0), else_=1), Equipment.asset_code
        ),
        page,
        page_size,
    )


@app.post(P + "/equipment", status_code=201)
def create_equipment(body: EquipmentInput, u=Depends(admin), db=Depends(session)):
    lab = get(db, Lab, body.lab_id)
    if not lab.is_active:
        raise HTTPException(409, "Lab is inactive")
    obj = Equipment(**body.model_dump())
    db.add(obj)
    db.flush()
    db.add(
        Outbox(
            event_type="EQUIPMENT_CREATED",
            aggregate_id=obj.id,
            payload={"equipment_id": obj.id, "sensors": DEFAULT_SENSORS},
        )
    )
    return commit(db, obj)


@app.get(P + "/equipment/{id}")
def equipment_detail(id: str, u=Depends(current), db=Depends(session)):
    eq = get(db, Equipment, id)
    if u.role == "STUDENT" and not eq.student_access:
        raise HTTPException(403, "该设备未向学生开放")
    return {**encode(eq), "lab": encode(get(db, Lab, eq.lab_id))}


@app.patch(P + "/equipment/{id}")
def update_equipment(
    id: str, body: EquipmentInput, u=Depends(admin), db=Depends(session)
):
    obj = db.scalar(select(Equipment).where(Equipment.id == id).with_for_update())
    if not obj:
        raise HTTPException(404, "Equipment not found")
    get(db, Lab, body.lab_id)
    if body.status == "DISABLED":
        ensure_equipment_can_disable(db, id)
    for k, v in body.model_dump().items():
        setattr(obj, k, v)
    return commit(db, obj)


def ensure_equipment_can_disable(db: Session, id: str):
    if db.scalar(
        select(func.count())
        .select_from(Reservation)
        .where(
            Reservation.equipment_id == id,
            Reservation.status.in_(["PENDING", "APPROVED", "ACTIVE"]),
            Reservation.end_at > now(),
        )
    ):
        raise HTTPException(
            409, "设备有尚未结束的有效预约，请先取消或完成这些预约，再停用设备。"
        )


@app.delete(P + "/equipment/{id}")
def delete_equipment(id: str, u=Depends(admin), db=Depends(session)):
    obj = db.scalar(select(Equipment).where(Equipment.id == id).with_for_update())
    if not obj:
        raise HTTPException(404, "Equipment not found")
    ensure_equipment_can_disable(db, id)
    obj.status = "DISABLED"
    return commit(db, obj)


@app.get(P + "/equipment/{id}/availability")
def availability(
    id: str,
    from_: AwareDatetime = Query(alias="from"),
    to: AwareDatetime = Query(),
    u=Depends(current),
    db=Depends(session),
):
    if from_ >= to or (to - from_).days > 31:
        raise HTTPException(422, "Invalid time range (maximum 31 days)")
    get(db, Equipment, id)
    stmt = (
        select(Reservation)
        .where(
            Reservation.equipment_id == id,
            Reservation.start_at < to,
            Reservation.end_at > from_,
            Reservation.status.in_(["PENDING", "APPROVED", "ACTIVE"]),
        )
        .order_by(Reservation.start_at)
    )
    return {
        "occupied": [
            {
                "start_at": r.start_at,
                "end_at": r.end_at,
                "status": r.status,
                "can_edit": u.role == "ADMIN" or r.user_id == u.id,
                **(
                    {
                        "id": r.id,
                        "version": r.version,
                        "purpose": r.purpose,
                        "equipment_id": r.equipment_id,
                    }
                    if u.role == "ADMIN" or r.user_id == u.id
                    else {}
                ),
            }
            for r in db.scalars(stmt)
        ]
    }


@app.get(P + "/reservations")
def reservations(
    equipment_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    u=Depends(current),
    db=Depends(session),
):
    if u.role == "TECHNICIAN":
        raise HTTPException(403, "Reservations are for students and administrators")
    stmt = select(Reservation)
    if u.role != "ADMIN":
        stmt = stmt.where(Reservation.user_id == u.id)
    if equipment_id:
        stmt = stmt.where(Reservation.equipment_id == equipment_id)
    return paginate(
        db,
        stmt.order_by(Reservation.start_at.desc(), Reservation.created_at.desc()),
        page,
        page_size,
    )


@app.post(P + "/reservations", status_code=201)
def create_reservation(
    body: Booking,
    key: str = Header(alias="Idempotency-Key", min_length=1, max_length=120),
    u=Depends(current),
    db=Depends(session),
):
    with reservation_lock(body.equipment_id):
        return book_equipment(body, key, u, db)


def book_equipment(body, key, u, db):
    if u.role == "TECHNICIAN":
        raise HTTPException(403, "Technicians cannot reserve equipment")
    old = db.scalar(
        select(Reservation).where(
            Reservation.user_id == u.id, Reservation.idempotency_key == key
        )
    )
    if old:
        if any(getattr(old, k) != v for k, v in body.model_dump().items()):
            raise HTTPException(409, "Idempotency key reused with different body")
        return encode(old)
    eq = db.scalar(
        select(Equipment).where(Equipment.id == body.equipment_id).with_for_update()
    )
    if not eq:
        raise HTTPException(404, "Equipment not found")
    old = db.scalar(
        select(Reservation).where(
            Reservation.user_id == u.id, Reservation.idempotency_key == key
        )
    )
    if old:
        if any(getattr(old, k) != v for k, v in body.model_dump().items()):
            raise HTTPException(409, "Idempotency key reused")
        return encode(old)
    from .reservation_service import validate_booking

    validate_booking(db, eq, body, u)
    obj = Reservation(**body.model_dump(), user_id=u.id, idempotency_key=key)
    db.add(obj)
    return commit(db, obj)


@app.post(P + "/reservations/{id}/{action}")
def reservation_action(id: str, action: str, u=Depends(current), db=Depends(session)):
    obj = db.scalar(select(Reservation).where(Reservation.id == id).with_for_update())
    if not obj:
        raise HTTPException(404, "Reservation not found")
    if u.role != "ADMIN" and (u.id != obj.user_id or action != "cancel"):
        raise HTTPException(403, "Not permitted")
    targets = {
        "approve": "APPROVED",
        "reject": "REJECTED",
        "cancel": "CANCELLED",
        "complete": "COMPLETED",
    }
    if action not in targets:
        raise HTTPException(404, "Unknown action")
    allowed = {
        "approve": ["PENDING"],
        "reject": ["PENDING"],
        "cancel": ["PENDING", "APPROVED"],
        "complete": ["APPROVED", "ACTIVE"],
    }
    if obj.status not in allowed[action]:
        raise HTTPException(409, "Invalid reservation transition")
    if action == "cancel" and u.role != "ADMIN" and obj.start_at <= now():
        raise HTTPException(409, "Already started")
    obj.status = targets[action]
    obj.version += 1
    return commit(db, obj)


@app.post(P + "/telemetry/ingest", status_code=202)
def ingest(
    body: Telemetry | list[Telemetry],
    x_api_key: str = Header(default=""),
    db=Depends(session),
):
    if not SIMULATOR_API_KEY or not secrets.compare_digest(
        x_api_key, SIMULATOR_API_KEY
    ):
        raise HTTPException(401, "Invalid simulator API key")
    items = body if isinstance(body, list) else [body]
    if not items or len(items) > 1000:
        raise HTTPException(422, "Batch size must be 1–1000")
    accepted = duplicates = 0
    for item in items:
        get(db, Equipment, item.equipment_id)
        payload = item.model_dump(mode="json")
        event_id = "telemetry:" + item.event_id
        old = db.get(Outbox, event_id)
        if old:
            if old.payload != payload:
                raise HTTPException(409, "event_id payload mismatch")
            duplicates += 1
            continue
        from sqlalchemy.dialects.postgresql import insert

        inserted = db.execute(
            insert(Outbox)
            .values(
                id=event_id,
                event_type="TELEMETRY",
                aggregate_id=item.equipment_id,
                payload=payload,
            )
            .on_conflict_do_nothing(index_elements=["id"])
            .returning(Outbox.id)
        ).scalar_one_or_none()
        if inserted:
            accepted += 1
        else:
            existing = db.get(Outbox, event_id)
            if existing.payload != payload:
                raise HTTPException(409, "Concurrent event_id payload mismatch")
            duplicates += 1
    db.commit()
    return {
        "accepted": accepted,
        "duplicates": duplicates,
        "processing": "QUEUED",
        "source": "SIMULATED",
    }


def time_filter(from_, to, field="timestamp"):
    if from_ and to and from_ >= to:
        raise HTTPException(422, "Invalid time range")
    result = {}
    if from_:
        result["$gte"] = from_
    if to:
        result["$lte"] = to
    return {field: result} if result else {}


@app.get(P + "/equipment/{id}/telemetry/latest")
@app.get(P + "/equipment/{id}/snapshot")
def latest(id: str, u=Depends(current), db=Depends(session)):
    get(db, Equipment, id)
    try:
        snapshot = cache.hget(f"equipment:{id}:snapshot", "document")
        if snapshot:
            doc = json.loads(snapshot)
            return public_telemetry(doc, u)
    except RedisError:
        log.warning("snapshot_cache_degraded")
    doc = mongo.telemetry_events.find_one(
        {"equipment_id": id}, sort=[("timestamp", -1)]
    )
    if doc:
        try:
            cache.hset(f"equipment:{id}:snapshot", "document", json.dumps(encode(doc)))
            cache.expire(f"equipment:{id}:snapshot", 60)
        except RedisError:
            pass
    return public_telemetry(encode(doc), u) if doc else None


def public_telemetry(doc, u):
    if u.role != "STUDENT":
        return doc
    return {
        k: v
        for k, v in doc.items()
        if k
        in [
            "event_id",
            "equipment_id",
            "timestamp",
            "temperature",
            "power",
            "vibration",
            "runtime_hours",
            "source",
            "health_score",
            "severity",
        ]
    }


@app.get(P + "/equipment/{id}/telemetry/history")
@app.get(P + "/equipment/{id}/sensor-trends")
def trends(
    id: str,
    from_: AwareDatetime | None = Query(None, alias="from"),
    to: AwareDatetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    u=Depends(current),
    db=Depends(session),
):
    get(db, Equipment, id)
    query = {"equipment_id": id, **time_filter(from_, to)}
    docs = list(
        mongo.telemetry_events.find(query, {"_id": 0})
        .sort("timestamp", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return page_result(
        [public_telemetry(d, u) for d in docs],
        page,
        page_size,
        mongo.telemetry_events.count_documents(query),
    )


@app.get(P + "/alerts/summary")
def alerts_summary(u=Depends(staff)):
    start = now().replace(hour=0, minute=0, second=0, microsecond=0)
    return {
        "open": mongo.alert_events.count_documents({"active": True}),
        "critical": mongo.alert_events.count_documents(
            {"active": True, "severity": "CRITICAL"}
        ),
        "warning": mongo.alert_events.count_documents(
            {"active": True, "severity": "WARNING"}
        ),
        "resolved_today_utc": mongo.alert_events.count_documents(
            {"status": "RESOLVED", "resolved_at": {"$gte": start}}
        ),
    }


@app.get(P + "/alerts")
def alerts(
    severity: str | None = None,
    status: str | None = None,
    equipment_id: str | None = None,
    from_: AwareDatetime | None = Query(None, alias="from"),
    to: AwareDatetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    u=Depends(staff),
):
    q = {
        k: v
        for k, v in {
            "severity": severity,
            "status": status,
            "equipment_id": equipment_id,
        }.items()
        if v
    }
    q.update(time_filter(from_, to, "created_at"))
    return page_result(
        list(
            mongo.alert_events.find(q, {"_id": 0})
            .sort("created_at", -1)
            .skip((page - 1) * page_size)
            .limit(page_size)
        ),
        page,
        page_size,
        mongo.alert_events.count_documents(q),
    )


@app.post(P + "/alerts/{id}/{action}")
def alert_action(id: str, action: str, u=Depends(staff), db=Depends(session)):
    obj = mongo.alert_events.find_one({"alert_id": id})
    if not obj:
        raise HTTPException(404, "Alert not found")
    if action not in ("acknowledge", "resolve"):
        raise HTTPException(404, "Unknown action")
    if action == "resolve":
        t = db.scalar(select(Ticket).where(Ticket.source_alert_id == id))
        if t and t.status != "CLOSED":
            raise HTTPException(409, "Close the linked repair ticket first")
    update = {
        "status": "ACKNOWLEDGED" if action == "acknowledge" else "RESOLVED",
        action + "d_at": now(),
        "actor_id": u.id,
    }
    if action == "resolve":
        update["active"] = False
    mongo.alert_events.update_one({"alert_id": id}, {"$set": update})
    invalidate()
    return {"status": update["status"]}


@app.get(P + "/maintenance/board")
@app.get(P + "/maintenance/tickets")
def tickets(
    status: str | None = None,
    severity: str | None = None,
    assignee_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=100),
    u=Depends(staff),
    db=Depends(session),
):
    stmt = select(Ticket)
    if u.role == "TECHNICIAN":
        stmt = stmt.where(Ticket.assignee_id == u.id)
    if status:
        stmt = stmt.where(Ticket.status == status)
    if severity:
        stmt = stmt.where(Ticket.severity == severity)
    if assignee_id:
        stmt = stmt.where(Ticket.assignee_id == assignee_id)
    return paginate(db, stmt.order_by(Ticket.created_at.desc()), page, page_size)


@app.post(P + "/maintenance/tickets", status_code=201)
def create_ticket(body: TicketCreate, u=Depends(admin), db=Depends(session)):
    eq = get(db, Equipment, body.equipment_id)
    eq.status = "MAINTENANCE"
    obj = Ticket(**body.model_dump())
    db.add(obj)
    db.flush()
    db.add(
        TicketEvent(ticket_id=obj.id, actor_id=u.id, to_status="NEW", note="手动创建")
    )
    return commit(db, obj)


@app.get(P + "/maintenance/tickets/{id}")
def ticket_detail(id: str, u=Depends(staff), db=Depends(session)):
    t = get(db, Ticket, id)
    ticket_access(u, t)
    events = list(
        db.scalars(
            select(TicketEvent)
            .where(TicketEvent.ticket_id == id)
            .order_by(TicketEvent.created_at)
        )
    )
    parts = list(db.scalars(select(TicketPart).where(TicketPart.ticket_id == id)))
    return {**encode(t), "events": encode(events), "parts": encode(parts)}


@app.post(P + "/maintenance/tickets/{id}/transition")
def ticket_transition(id: str, body: Transition, u=Depends(staff), db=Depends(session)):
    t = db.scalar(select(Ticket).where(Ticket.id == id).with_for_update())
    if not t:
        raise HTTPException(404, "Ticket not found")
    return commit(db, transition(db, t, u, body))


@app.get(P + "/maintenance/technicians")
def technicians(availability: str | None = None, u=Depends(staff), db=Depends(session)):
    result = []
    for t in db.scalars(select(Technician)):
        if availability and t.availability_status != availability:
            continue
        person = get(db, User, t.user_id)
        if not person.is_active:
            continue
        jobs = list(
            db.scalars(
                select(Ticket).where(
                    Ticket.assignee_id == t.user_id, Ticket.status != "CLOSED"
                )
            )
        )
        response = [
            (j.first_response_at - j.created_at).total_seconds() / 60
            for j in jobs
            if j.first_response_at
        ]
        result.append(
            {
                **encode(t),
                "display_name": person.display_name,
                "tasks": encode(jobs),
                "workload": len(jobs),
                "response_minutes": round(sum(response) / len(response), 1)
                if response
                else None,
                "progress": round(
                    100
                    * sum(j.status in ("VERIFY", "RESOLVED") for j in jobs)
                    / len(jobs)
                )
                if jobs
                else 0,
            }
        )
    return page_result(result)


@app.patch(P + "/maintenance/technicians/{id}/presence")
def presence(id: str, body: Presence, u=Depends(staff), db=Depends(session)):
    if u.role != "ADMIN" and u.id != id:
        raise HTTPException(403, "Only own presence may be updated")
    obj = get(db, Technician, id)
    obj.availability_status = body.availability_status
    return commit(db, obj)


@app.get(P + "/maintenance/operations/summary")
def operations(
    range: Literal["7d", "30d", "90d"] = "30d", u=Depends(staff), db=Depends(session)
):
    start = now() - timedelta(days=int(range[:-1]))
    all_jobs = list(db.scalars(select(Ticket)))
    jobs = [t for t in all_jobs if t.created_at >= start]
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
    urgent = [t for t in jobs if t.severity == "CRITICAL" and t.first_response_at]
    completed = [t for t in jobs if t.status in ("RESOLVED", "CLOSED")]
    reworked = set(
        db.scalars(
            select(TicketEvent.ticket_id).where(
                TicketEvent.ticket_id.in_([t.id for t in jobs]),
                TicketEvent.from_status == "VERIFY",
                TicketEvent.to_status == "IN_PROGRESS",
            )
        )
    )
    daily = {}
    for t in completed:
        day = t.resolved_at.date().isoformat()
        daily[day] = daily.get(day, 0) + 1
    low = db.scalar(
        select(func.count())
        .select_from(Part)
        .join(Stock)
        .where(
            Stock.quantity_on_hand - Stock.reserved_quantity < Part.minimum_stock,
            Part.active == True,
        )
    )
    return {
        "range": range,
        "active_orders": sum(t.status != "CLOSED" for t in all_jobs),
        "available_technicians": db.scalar(
            select(func.count())
            .select_from(Technician)
            .where(Technician.availability_status.in_(["AVAILABLE", "ON_SITE"]))
        ),
        "equipment_under_repair": db.scalar(
            select(func.count())
            .select_from(Equipment)
            .where(Equipment.status == "MAINTENANCE")
        ),
        "critical_alerts": mongo.alert_events.count_documents(
            {"active": True, "severity": "CRITICAL"}
        ),
        "mean_response_minutes": round(sum(responses) / len(responses), 2)
        if responses
        else None,
        "mean_repair_hours": round(sum(repairs) / len(repairs), 2) if repairs else None,
        "completed": len(completed),
        "rework_rate": round(100 * len(reworked) / len(jobs), 2) if jobs else None,
        "urgent_sla_rate": round(
            100
            * sum(t.first_response_at <= t.sla_due_at for t in urgent if t.sla_due_at)
            / len(urgent),
            1,
        )
        if urgent
        else None,
        "low_stock": low,
        "trend": [{"date": k, "completed": v} for k, v in sorted(daily.items())],
        "definition": "按创建时间归入范围；首次响应=首次开始-创建；修复=解决-首次开始；紧急 SLA=已响应紧急工单中准时响应占比；无样本返回 null",
    }


@app.get(P + "/inventory/parts")
def parts(u=Depends(staff), db=Depends(session)):
    return page_result(
        [
            {
                **encode(p),
                **{k: v for k, v in encode(s).items() if k != "spare_part_id"},
                "available": s.quantity_on_hand - s.reserved_quantity,
            }
            for p, s in db.execute(select(Part, Stock).join(Stock)).all()
        ]
    )


@app.post(P + "/inventory/parts", status_code=201)
def create_part(body: PartInput, u=Depends(admin), db=Depends(session)):
    p = Part(**body.model_dump())
    db.add(p)
    db.flush()
    db.add(Stock(spare_part_id=p.id))
    return commit(db, p)


@app.patch(P + "/inventory/parts/{id}")
def edit_part(id: str, body: PartInput, u=Depends(admin), db=Depends(session)):
    p = get(db, Part, id)
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    return commit(db, p)


@app.get(P + "/inventory/transactions")
def transactions(
    part_id: str | None = None,
    ticket_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    u=Depends(staff),
    db=Depends(session),
):
    stmt = select(StockTransaction)
    if part_id:
        stmt = stmt.where(StockTransaction.spare_part_id == part_id)
    if ticket_id:
        stmt = stmt.where(StockTransaction.ticket_id == ticket_id)
    return paginate(
        db, stmt.order_by(StockTransaction.created_at.desc()), page, page_size
    )


@app.post(P + "/inventory/transactions", status_code=201)
def create_transaction(
    body: StockInput,
    key: str = Header(alias="Idempotency-Key", min_length=1, max_length=120),
    u=Depends(staff),
    db=Depends(session),
):
    return commit(db, stock_move(db, u, body, key))


@app.get(P + "/inventory/purchase-requests")
def purchases(u=Depends(staff), db=Depends(session)):
    return page_result(
        list(db.scalars(select(Purchase).order_by(Purchase.created_at.desc())))
    )


@app.post(P + "/inventory/purchase-requests", status_code=201)
def purchase(body: PurchaseInput, u=Depends(staff), db=Depends(session)):
    get(db, Part, body.spare_part_id)
    obj = Purchase(**body.model_dump(), requested_by=u.id)
    db.add(obj)
    return commit(db, obj)


@app.post(P + "/inventory/purchase-requests/{id}/{action}")
def purchase_action(id: str, action: str, u=Depends(admin), db=Depends(session)):
    p = db.scalar(select(Purchase).where(Purchase.id == id).with_for_update())
    if not p:
        raise HTTPException(404, "Purchase request not found")
    if action == "approve" and p.status == "PENDING":
        p.status = "APPROVED"
        p.approved_by = u.id
    elif action == "receive" and p.status == "APPROVED":
        stock_move(
            db,
            u,
            StockInput(
                spare_part_id=p.spare_part_id,
                kind="RECEIPT",
                quantity=p.quantity,
                note="内部采购申请收货确认",
            ),
            f"purchase:{id}",
        )
        p.status = "RECEIVED"
    else:
        raise HTTPException(409, "Invalid purchase transition")
    return commit(db, p)


@app.get(P + "/equipment/{id}/health-overview")
def health_overview(
    id: str,
    from_: AwareDatetime | None = Query(None, alias="from"),
    to: AwareDatetime | None = None,
    u=Depends(staff),
    db=Depends(session),
):
    eq = get(db, Equipment, id)
    profile = mongo.equipment_profiles.find_one({"equipment_id": id}, {"_id": 0}) or {
        "equipment_id": id,
        "sensors": eq.threshold_config.get("sensors", DEFAULT_SENSORS),
    }
    last = mongo.telemetry_events.find_one(
        {"equipment_id": id}, {"_id": 0}, sort=[("timestamp", -1)]
    )
    diagnostic = mongo.diagnostic_events.find_one(
        {"equipment_id": id}, {"_id": 0}, sort=[("generated_at", -1)]
    )
    events = list(
        db.scalars(
            select(Outbox)
            .where(Outbox.aggregate_id == id)
            .order_by(Outbox.created_at.desc())
            .limit(10)
        )
    )
    alarm_trend = list(
        mongo.telemetry_events.aggregate(
            [
                {
                    "$match": {
                        "equipment_id": id,
                        **time_filter(from_ or now() - timedelta(days=1), to),
                    }
                },
                {
                    "$group": {
                        "_id": {
                            "hour": {
                                "$dateToString": {
                                    "format": "%Y-%m-%dT%H:00Z",
                                    "date": "$timestamp",
                                }
                            },
                            "severity": "$severity",
                        },
                        "count": {"$sum": 1},
                    }
                },
                {"$sort": {"_id.hour": 1}},
            ]
        )
    )
    return {
        "equipment": encode(eq),
        "lab": encode(get(db, Lab, eq.lab_id)),
        "profile": encode(profile or {}),
        "latest": last,
        "diagnostic": diagnostic,
        "processing": encode(events),
        "alarm_trend": alarm_trend,
        "health_notice": "健康分越高越健康；维修关闭后须新遥测验证。异常指数越高越异常。",
    }


@app.get(P + "/equipment/{id}/diagnostics")
def diagnostics(id: str, u=Depends(staff)):
    return page_result(
        list(
            mongo.diagnostic_events.find({"equipment_id": id}, {"_id": 0})
            .sort("generated_at", -1)
            .limit(100)
        )
    )


@app.post(P + "/diagnostics/{id}/review")
def review(id: str, body: ProfileEdit, u=Depends(staff)):
    result = mongo.diagnostic_events.update_one(
        {"diagnostic_id": id},
        {
            "$set": {
                "review_status": "REVIEWED",
                "reviewed_by": u.id,
                "review_note": body.display_name,
                "reviewed_at": now(),
            }
        },
    )
    if not result.matched_count:
        raise HTTPException(404, "Diagnostic not found")
    return {"status": "REVIEWED"}


@app.get(P + "/equipment/{id}/service-history")
def service_history(id: str, u=Depends(staff), db=Depends(session)):
    get(db, Equipment, id)
    return page_result(
        list(
            db.scalars(
                select(Ticket)
                .where(Ticket.equipment_id == id)
                .order_by(Ticket.created_at.desc())
            )
        )
    )


@app.get(P + "/equipment/{id}/alarms")
def equipment_alarms(id: str, u=Depends(staff)):
    return page_result(
        list(
            mongo.alert_events.find({"equipment_id": id}, {"_id": 0})
            .sort("created_at", -1)
            .limit(100)
        )
    )


@app.put(P + "/equipment/{id}/rules")
def rules(id: str, body: RuleConfig, u=Depends(admin), db=Depends(session)):
    eq = get(db, Equipment, id)
    eq.threshold_config = body.model_dump()
    db.add(
        Outbox(
            event_type="RULE_CONFIG",
            aggregate_id=id,
            payload={"equipment_id": id, **body.model_dump()},
        )
    )
    return commit(db, eq)


@app.get(P + "/dashboard/summary")
def dashboard(u=Depends(current), db=Depends(session)):
    try:
        value = cache.get("dashboard:summary")
        if value:
            cache.incr("cache:hits")
            return {**json.loads(value), "cache": "HIT"}
        cache.incr("cache:misses")
    except RedisError:
        log.warning("dashboard_cache_degraded")
    counts = dict(
        db.execute(
            select(Equipment.status, func.count()).group_by(Equipment.status)
        ).all()
    )
    result = {
        "total_equipment": sum(counts.values()),
        "in_use": counts.get("IN_USE", 0),
        "open_alerts": mongo.alert_events.count_documents({"active": True}),
        "pending_reservations": db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(Reservation.status == "PENDING")
        ),
        "distribution": [{"name": k, "value": v} for k, v in counts.items()],
        "health_ranking": encode(
            list(
                db.scalars(
                    select(Equipment)
                    .where(Equipment.health_score.is_not(None))
                    .order_by(Equipment.health_score.desc())
                    .limit(10)
                )
            )
        ),
    }
    utilization = db.execute(
        select(
            Equipment.id,
            Equipment.name,
            func.coalesce(
                func.sum(
                    func.extract("epoch", Reservation.end_at - Reservation.start_at)
                ),
                0,
            ).label("seconds"),
        )
        .outerjoin(
            Reservation,
            (Reservation.equipment_id == Equipment.id)
            & (Reservation.status.in_(["APPROVED", "ACTIVE", "COMPLETED"])),
        )
        .group_by(Equipment.id)
        .order_by(text("seconds DESC"))
        .limit(10)
    ).all()
    result["utilization_ranking"] = [
        {
            "id": r.id,
            "name": r.name,
            "reserved_hours": round(float(r.seconds) / 3600, 2),
        }
        for r in utilization
    ]
    try:
        # Four SQL reads and one Mongo count, excluding JWT user lookup.
        cache.incrby("cache:database_reads", 5)
        cache.setex("dashboard:summary", 30, json.dumps(result))
        if result["utilization_ranking"]:
            cache.zadd(
                "ranking:utilization",
                {r["id"]: r["reserved_hours"] for r in result["utilization_ranking"]},
            )
    except RedisError:
        pass
    return {**result, "cache": "MISS"}


@app.get(P + "/dashboard/cache-stats")
def cache_stats(u=Depends(admin)):
    try:
        return {
            k: int(cache.get("cache:" + k) or 0)
            for k in ["hits", "misses", "database_reads"]
        }
    except RedisError:
        raise HTTPException(503, "Redis unavailable")


@app.get(P + "/admin/outbox")
def outbox(u=Depends(admin), db=Depends(session)):
    return page_result(
        list(
            db.scalars(
                select(Outbox)
                .where(Outbox.status != "DELIVERED")
                .order_by(Outbox.created_at)
                .limit(100)
            )
        )
    )


@app.post(P + "/admin/outbox/{id}/replay")
def replay(id: str, u=Depends(admin), db=Depends(session)):
    obj = get(db, Outbox, id)
    if obj.status not in ("FAILED", "DEAD_LETTER"):
        raise HTTPException(409, "Only failed events can be replayed")
    obj.status = "PENDING"
    obj.next_attempt_at = now()
    obj.attempts = 0
    return commit(db, obj)


@app.post(P + "/admin/simulator/{id}/{mode}")
def simulator_mode(
    id: str, mode: Literal["normal", "anomaly"], u=Depends(admin), db=Depends(session)
):
    get(db, Equipment, id)
    mongo.equipment_profiles.update_one(
        {"equipment_id": id}, {"$set": {"simulator_mode": mode}}, upsert=True
    )
    return {"mode": mode, "source": "SIMULATED"}


from .extended import router as extended_router

app.include_router(extended_router)

from .analytics import router as analytics_router

app.include_router(analytics_router)

from .catalog import router as catalog_router

app.include_router(catalog_router)
