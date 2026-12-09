"""Add management reporting and outbox tables without modifying existing records."""
from alembic import op
from app.reporting_models import REPORTING_TABLES

revision = '0003_management_reporting'
down_revision = '0002_live_platform'


def upgrade():
    for model in REPORTING_TABLES:
        model.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    for model in reversed(REPORTING_TABLES):
        model.__table__.drop(op.get_bind(), checkfirst=True)
