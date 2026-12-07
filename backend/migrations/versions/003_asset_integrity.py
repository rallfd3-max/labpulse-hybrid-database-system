"""Serial numbers and explicit health/source identity bounds."""

from alembic import op
import sqlalchemy as sa

revision = "003"
down_revision = "002"


def upgrade():
    inspector = sa.inspect(op.get_bind())
    if "serial_number" not in {c["name"] for c in inspector.get_columns("equipment")}:
        op.add_column(
            "equipment",
            sa.Column(
                "serial_number", sa.String(120), nullable=False, server_default=""
            ),
        )
    if "equipment_health_range" not in {
        c["name"] for c in inspector.get_check_constraints("equipment")
    }:
        op.create_check_constraint(
            "equipment_health_range",
            "equipment",
            "health_score IS NULL OR health_score BETWEEN 0 AND 100",
        )
    op.alter_column(
        "maintenance_tickets",
        "source_alert_id",
        type_=sa.String(256),
        existing_type=sa.String(120),
    )


def downgrade():
    op.drop_constraint("equipment_health_range", "equipment", type_="check")
    op.drop_column("equipment", "serial_number")
    op.alter_column(
        "maintenance_tickets",
        "source_alert_id",
        type_=sa.String(120),
        existing_type=sa.String(256),
    )
