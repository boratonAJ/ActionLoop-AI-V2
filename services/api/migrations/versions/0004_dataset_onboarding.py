"""Add a tenant-scoped staging and lineage table without changing observations."""
from alembic import op

from app.models import DatasetOnboarding

revision = '0004_dataset_onboarding'
down_revision = '0003_insight_to_action'


def upgrade():
    DatasetOnboarding.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    DatasetOnboarding.__table__.drop(op.get_bind(), checkfirst=True)
