"""Student catalog metadata and versioned reservation moves."""

from alembic import op
import sqlalchemy as sa

revision = "004"
down_revision = "003"


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = {c["name"] for c in inspector.get_columns("equipment")}
    for col in [
        sa.Column(
            "student_access", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column("usage_notes", sa.Text(), nullable=False, server_default=""),
    ]:
        if col.name not in existing:
            op.add_column("equipment", col)
    existing = {c["name"] for c in inspector.get_columns("reservations")}
    for col in [
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("source", sa.String(16), nullable=False, server_default="USER"),
    ]:
        if col.name not in existing:
            op.add_column("reservations", col)


def downgrade():
    op.drop_column("reservations", "source")
    op.drop_column("reservations", "version")
    op.drop_column("equipment", "usage_notes")
    op.drop_column("equipment", "student_access")
