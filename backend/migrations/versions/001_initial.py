"""Initial hybrid domain schema and database integrity constraints."""

from alembic import op
from app.db import Base
from app import models

revision = "001"
down_revision = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    initial_tables = [
        "users",
        "laboratories",
        "equipment",
        "reservations",
        "technician_profiles",
        "maintenance_tickets",
        "maintenance_ticket_events",
        "spare_parts",
        "spare_part_stock",
        "spare_part_transactions",
        "maintenance_ticket_parts",
        "purchase_requests",
        "outbox_events",
    ]
    Base.metadata.create_all(
        op.get_bind(), tables=[Base.metadata.tables[name] for name in initial_tables]
    )
    op.execute("""ALTER TABLE reservations ADD CONSTRAINT reservations_no_overlap
    EXCLUDE USING gist (equipment_id WITH =, tstzrange(start_at,end_at,'[)') WITH &&)
    WHERE (status IN ('PENDING','APPROVED','ACTIVE'))""")
    op.execute("""CREATE FUNCTION immutable_ledger() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN RAISE EXCEPTION 'append-only ledger'; END; $$""")
    for table in ["spare_part_transactions", "maintenance_ticket_events"]:
        op.execute(
            f"CREATE TRIGGER immutable_rows BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION immutable_ledger()"
        )


def downgrade():
    Base.metadata.drop_all(op.get_bind())
    op.execute("DROP FUNCTION immutable_ledger()")
