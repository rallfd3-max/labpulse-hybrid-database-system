"""Append-only authenticated business audit."""

from alembic import op
from app.models import AuditLog

revision = "002"
down_revision = "001"


def upgrade():
    AuditLog.__table__.create(op.get_bind())
    op.execute(
        "CREATE TRIGGER immutable_rows BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION immutable_ledger()"
    )


def downgrade():
    AuditLog.__table__.drop(op.get_bind())
