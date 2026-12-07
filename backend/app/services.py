from datetime import timedelta
from sqlalchemy import select, func
from fastapi import HTTPException
from .models import *
from .schemas import StockInput
from .rules import TRANSITIONS
from .db import invalidate


def get(db, model, key):
    obj = db.get(model, key)
    if not obj:
        raise HTTPException(404, "Record not found")
    return obj


def ticket_access(user, ticket):
    if user.role == "TECHNICIAN" and ticket.assignee_id != user.id:
        raise HTTPException(403, "Only assigned technician may modify this ticket")


def transition(db, t, user, body):
    ticket_access(user, t)
    if body.expected_version != t.version:
        raise HTTPException(409, "Version conflict; refresh and retry")
    target = body.target_status
    if target not in TRANSITIONS[t.status]:
        raise HTTPException(409, "Invalid ticket transition")
    if target in ("ASSIGNED", "RESOLVED", "CLOSED") and user.role != "ADMIN":
        raise HTTPException(403, "Administrator verification required")
    if target == "ASSIGNED":
        assignee = get(db, User, body.assignee_id)
        if assignee.role != "TECHNICIAN" or not assignee.is_active:
            raise HTTPException(422, "Active technician required")
        t.assignee_id = assignee.id
    if target == "VERIFY":
        if not body.note or not body.fault_cause:
            raise HTTPException(422, "Repair result and fault cause required")
        t.resolution = body.note
        t.fault_cause = body.fault_cause
        t.verify_at = now()
    if target == "IN_PROGRESS" and not t.first_response_at:
        t.first_response_at = now()
    if target == "RESOLVED":
        t.resolved_at = now()
    db.add(
        TicketEvent(
            ticket_id=t.id,
            actor_id=user.id,
            from_status=t.status,
            to_status=target,
            note=body.note,
        )
    )
    t.status = target
    t.version += 1
    eq = get(db, Equipment, t.equipment_id)
    if eq.status != "DISABLED":
        eq.status = "MAINTENANCE"
    if target == "CLOSED":
        reserved = db.scalar(
            select(func.coalesce(func.sum(StockTransaction.quantity), 0)).where(
                StockTransaction.ticket_id == t.id, StockTransaction.kind == "RESERVE"
            )
        )
        released = db.scalar(
            select(func.coalesce(func.sum(StockTransaction.quantity), 0)).where(
                StockTransaction.ticket_id == t.id, StockTransaction.kind == "RELEASE"
            )
        )
        if reserved > released:
            raise HTTPException(409, "Release reserved parts before closing the ticket")
        t.closed_at = now()
        other = db.scalar(
            select(func.count())
            .select_from(Ticket)
            .where(
                Ticket.equipment_id == eq.id,
                Ticket.id != t.id,
                Ticket.status != "CLOSED",
            )
        )
        if not other and eq.status != "DISABLED":
            eq.status = "OFFLINE"
        # Mongo alarm status is a retried outbox side effect, never an untracked dual write.
        db.add(
            Outbox(
                event_type="TICKET_CLOSED",
                aggregate_id=t.id,
                payload={"equipment_id": eq.id, "alert_id": t.source_alert_id},
            )
        )
    invalidate()
    return t


def stock_move(db, user, body: StockInput, key):
    old = db.scalar(
        select(StockTransaction).where(StockTransaction.idempotency_key == key)
    )
    if old:
        if old.actor_id != user.id or any(
            getattr(old, k) != getattr(body, k)
            for k in ["spare_part_id", "ticket_id", "kind", "quantity", "note"]
        ):
            raise HTTPException(409, "Idempotency key reused with different request")
        return old
    s = db.scalar(
        select(Stock).where(Stock.spare_part_id == body.spare_part_id).with_for_update()
    )
    if not s:
        raise HTTPException(404, "Part stock not found")
    if not get(db, Part, body.spare_part_id).active:
        raise HTTPException(409, "Part is disabled")
    # Recheck after obtaining the stock lock: a simultaneous duplicate may have committed.
    old = db.scalar(
        select(StockTransaction).where(StockTransaction.idempotency_key == key)
    )
    if old:
        if old.actor_id != user.id or any(
            getattr(old, k) != getattr(body, k)
            for k in ["spare_part_id", "ticket_id", "kind", "quantity", "note"]
        ):
            raise HTTPException(409, "Idempotency key reused")
        return old
    if body.kind in ("RECEIPT", "ADJUSTMENT") and user.role != "ADMIN":
        raise HTTPException(403, "Administrator required")
    tp = None
    if body.ticket_id:
        t = get(db, Ticket, body.ticket_id)
        ticket_access(user, t)
        if t.status in ("CLOSED", "RESOLVED"):
            raise HTTPException(409, "Ticket no longer accepts parts")
        tp = db.scalar(
            select(TicketPart)
            .where(
                TicketPart.ticket_id == t.id,
                TicketPart.spare_part_id == body.spare_part_id,
            )
            .with_for_update()
        )
        if not tp:
            tp = TicketPart(
                ticket_id=t.id, spare_part_id=body.spare_part_id, quantity=0
            )
            db.add(tp)
    qty = body.quantity
    if body.kind == "ISSUE":
        if s.quantity_on_hand - s.reserved_quantity < qty:
            raise HTTPException(409, "Insufficient available stock")
        s.quantity_on_hand -= qty
        tp.quantity += qty
    elif body.kind == "RETURN":
        if tp.quantity < qty:
            raise HTTPException(409, "Return exceeds net issued quantity")
        tp.quantity -= qty
        s.quantity_on_hand += qty
    elif body.kind == "RESERVE":
        if s.quantity_on_hand - s.reserved_quantity < qty:
            raise HTTPException(409, "Insufficient available stock")
        s.reserved_quantity += qty
    elif body.kind == "RELEASE":
        reservations = db.scalar(
            select(func.coalesce(func.sum(StockTransaction.quantity), 0)).where(
                StockTransaction.ticket_id == body.ticket_id,
                StockTransaction.spare_part_id == body.spare_part_id,
                StockTransaction.kind == "RESERVE",
            )
        )
        released = db.scalar(
            select(func.coalesce(func.sum(StockTransaction.quantity), 0)).where(
                StockTransaction.ticket_id == body.ticket_id,
                StockTransaction.spare_part_id == body.spare_part_id,
                StockTransaction.kind == "RELEASE",
            )
        )
        if qty > reservations - released:
            raise HTTPException(409, "Release exceeds ticket reservations")
        s.reserved_quantity -= qty
    else:
        if s.quantity_on_hand + qty < s.reserved_quantity:
            raise HTTPException(
                409, "Stock cannot become negative or consume reservations"
            )
        s.quantity_on_hand += qty
    tx = StockTransaction(**body.model_dump(), actor_id=user.id, idempotency_key=key)
    db.add(tx)
    db.flush()
    invalidate()
    return tx
