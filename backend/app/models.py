from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import (
    String,
    Float,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


def uid():
    return str(uuid4())


def now():
    return datetime.now(timezone.utc)


class Record:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class User(Record, Base):
    __tablename__ = "users"
    username: Mapped[str] = mapped_column(String(80), unique=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (CheckConstraint("role IN ('ADMIN','TECHNICIAN','STUDENT')"),)


class Lab(Record, Base):
    __tablename__ = "laboratories"
    name: Mapped[str] = mapped_column(String(120))
    building: Mapped[str] = mapped_column(String(120), default="")
    room: Mapped[str] = mapped_column(String(80), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    opening_hours: Mapped[dict] = mapped_column(
        JSONB,
        default=lambda: {"start": "08:00", "end": "22:00", "timezone": "Asia/Shanghai"},
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Equipment(Record, Base):
    __tablename__ = "equipment"
    lab_id: Mapped[str] = mapped_column(ForeignKey("laboratories.id"), index=True)
    asset_code: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(80), default="Industrial")
    manufacturer: Mapped[str] = mapped_column(String(120), default="")
    model: Mapped[str] = mapped_column(String(120), default="")
    serial_number: Mapped[str] = mapped_column(String(120), default="")
    student_access: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true"
    )
    usage_notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(30), default="AVAILABLE", index=True)
    rated_power: Mapped[float] = mapped_column(Float, default=1000)
    health_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    threshold_config: Mapped[dict] = mapped_column(JSONB, default=dict)
    last_telemetry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    __table_args__ = (
        CheckConstraint("rated_power > 0"),
        CheckConstraint(
            "health_score IS NULL OR health_score BETWEEN 0 AND 100",
            name="equipment_health_range",
        ),
        CheckConstraint(
            "status IN ('AVAILABLE','IN_USE','MAINTENANCE','OFFLINE','DISABLED')"
        ),
    )


class Reservation(Record, Base):
    __tablename__ = "reservations"
    equipment_id: Mapped[str] = mapped_column(ForeignKey("equipment.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    purpose: Mapped[str] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(String(120))
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    source: Mapped[str] = mapped_column(
        String(16), default="USER", server_default="USER"
    )
    __table_args__ = (
        CheckConstraint("start_at < end_at"),
        UniqueConstraint("user_id", "idempotency_key"),
    )


class Technician(Base):
    __tablename__ = "technician_profiles"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    specialties: Mapped[list] = mapped_column(JSONB, default=list)
    certifications: Mapped[list] = mapped_column(JSONB, default=list)
    availability_status: Mapped[str] = mapped_column(String(20), default="AVAILABLE")
    site_label: Mapped[str] = mapped_column(String(120), default="Campus")


class Ticket(Record, Base):
    __tablename__ = "maintenance_tickets"
    equipment_id: Mapped[str] = mapped_column(ForeignKey("equipment.id"), index=True)
    source_alert_id: Mapped[str | None] = mapped_column(
        String(256), unique=True, nullable=True
    )
    assignee_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str] = mapped_column(String(20), default="WARNING")
    status: Mapped[str] = mapped_column(String(20), default="NEW", index=True)
    resolution: Mapped[str] = mapped_column(Text, default="")
    fault_cause: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    first_response_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verify_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sla_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class TicketEvent(Record, Base):
    __tablename__ = "maintenance_ticket_events"
    ticket_id: Mapped[str] = mapped_column(
        ForeignKey("maintenance_tickets.id"), index=True
    )
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(Text, default="")


class Part(Record, Base):
    __tablename__ = "spare_parts"
    sku: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(80), default="General")
    unit: Mapped[str] = mapped_column(String(30), default="pcs")
    minimum_stock: Mapped[int] = mapped_column(Integer, default=5)
    reorder_quantity: Mapped[int] = mapped_column(Integer, default=20)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (CheckConstraint("minimum_stock >= 0 AND reorder_quantity > 0"),)


class Stock(Base):
    __tablename__ = "spare_part_stock"
    spare_part_id: Mapped[str] = mapped_column(
        ForeignKey("spare_parts.id"), primary_key=True
    )
    location_code: Mapped[str] = mapped_column(String(80), default="MAIN")
    quantity_on_hand: Mapped[int] = mapped_column(Integer, default=0)
    reserved_quantity: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (
        CheckConstraint(
            "quantity_on_hand >= 0 AND reserved_quantity >= 0 AND quantity_on_hand >= reserved_quantity"
        ),
    )


class StockTransaction(Record, Base):
    __tablename__ = "spare_part_transactions"
    spare_part_id: Mapped[str] = mapped_column(ForeignKey("spare_parts.id"), index=True)
    ticket_id: Mapped[str | None] = mapped_column(
        ForeignKey("maintenance_tickets.id"), nullable=True
    )
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[int] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(Text, default="")
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)


class TicketPart(Record, Base):
    __tablename__ = "maintenance_ticket_parts"
    ticket_id: Mapped[str] = mapped_column(ForeignKey("maintenance_tickets.id"))
    spare_part_id: Mapped[str] = mapped_column(ForeignKey("spare_parts.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (
        UniqueConstraint("ticket_id", "spare_part_id"),
        CheckConstraint("quantity >= 0"),
    )


class Purchase(Record, Base):
    __tablename__ = "purchase_requests"
    spare_part_id: Mapped[str] = mapped_column(ForeignKey("spare_parts.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    requested_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    __table_args__ = (CheckConstraint("quantity > 0"),)


class Outbox(Record, Base):
    __tablename__ = "outbox_events"
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=uid)
    event_type: Mapped[str] = mapped_column(String(80))
    aggregate_id: Mapped[str] = mapped_column(String(120), index=True)
    payload: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, index=True
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AuditLog(Record, Base):
    __tablename__ = "audit_logs"
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    entity: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str] = mapped_column(String(160))
    action: Mapped[str] = mapped_column(String(20))
    changes: Mapped[dict] = mapped_column(JSONB)


from sqlalchemy import event, inspect
from sqlalchemy.orm import Session as ORMSession


@event.listens_for(ORMSession, "before_flush")
def audit_changes(session, flush_context, instances):
    actor = session.info.get("actor_id")
    if not actor:
        return
    tracked = (
        User,
        Lab,
        Equipment,
        Reservation,
        Technician,
        Ticket,
        Part,
        Stock,
        Purchase,
    )
    for obj in list(session.new) + list(session.dirty) + list(session.deleted):
        if not isinstance(obj, tracked) or not session.is_modified(
            obj, include_collections=False
        ):
            continue
        changes = {}
        for attr in inspect(obj).attrs:
            if attr.key in ("password_hash", "token_version"):
                continue
            if attr.history.has_changes():
                value = getattr(obj, attr.key)
                changes[attr.key] = (
                    value.isoformat() if isinstance(value, datetime) else value
                )
        if hasattr(obj, "id") and not obj.id:
            obj.id = uid()
        key = (
            getattr(obj, "id", None)
            or getattr(obj, "user_id", None)
            or getattr(obj, "spare_part_id", None)
        )
        session.add(
            AuditLog(
                actor_id=actor,
                entity=obj.__tablename__,
                entity_id=key,
                action="CREATE"
                if obj in session.new
                else "DELETE"
                if obj in session.deleted
                else "UPDATE",
                changes=changes,
            )
        )
