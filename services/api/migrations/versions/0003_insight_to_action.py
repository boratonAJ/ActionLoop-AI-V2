"""Add verified insights, intervention safeguards and review records."""
from alembic import op
from sqlalchemy import Column, String, Text, inspect

from app.models import VerifiedInsight

revision = '0003_insight_to_action'
down_revision = '0002_live_platform'

COLUMNS = {
    'interventions': [('review_date', String(10)), ('safeguards', Text()), ('insight_id', String(100))],
    'decisions': [('disposition', String(24)), ('evaluation_id', String(100))],
    'progress': [('event_type', String(24)), ('event_date', String(10))],
}


def upgrade():
    bind = op.get_bind()
    VerifiedInsight.__table__.create(bind, checkfirst=True)
    inspector = inspect(bind)
    for table, additions in COLUMNS.items():
        existing = {field['name'] for field in inspector.get_columns(table)}
        for name, data_type in additions:
            if name not in existing:
                op.add_column(table, Column(name, data_type, nullable=True))


def downgrade():
    for table, additions in COLUMNS.items():
        with op.batch_alter_table(table) as batch:
            for name, _ in additions:
                batch.drop_column(name)
    VerifiedInsight.__table__.drop(op.get_bind(), checkfirst=True)
