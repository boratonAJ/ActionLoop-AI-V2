"""Add versioned growth measurement and reviewed protocols without rewriting history.

The historical initial migration uses live metadata. Existence checks therefore
support both fresh installations and upgrades from the unified 2.1 release.
"""
from alembic import op
import sqlalchemy as sa

revision = '0006_growth_measurement'
down_revision = '0005_unified_release'
branch_labels = None
depends_on = None


def upgrade():
    # Registration imports contain schema only, never application routers.
    from app.growth_models import GROWTH_TABLES
    from app.growth_workflow_models import GrowthProtocol, GrowthDeliveryRecord
    bind = op.get_bind()
    for model in (*GROWTH_TABLES, GrowthProtocol, GrowthDeliveryRecord):
        model.__table__.create(bind, checkfirst=True)
    if 'lessons' in sa.inspect(bind).get_table_names():
        existing = {column['name'] for column in sa.inspect(bind).get_columns('lessons')}
        columns = [
            sa.Column('category', sa.String(24), nullable=False, server_default='outcome'),
            sa.Column('source_status', sa.String(24), nullable=False, server_default='calculated'),
            sa.Column('next_action', sa.Text(), nullable=False, server_default=''),
        ]
        for column in columns:
            if column.name not in existing:
                op.add_column('lessons', column)


def downgrade():
    # This is explicitly destructive and is never used as a data-preserving rollback.
    from app.growth_models import GROWTH_TABLES
    from app.growth_workflow_models import GrowthProtocol, GrowthDeliveryRecord
    bind = op.get_bind()
    for model in (GrowthDeliveryRecord, GrowthProtocol, *reversed(GROWTH_TABLES)):
        model.__table__.drop(bind, checkfirst=True)
    if 'lessons' in sa.inspect(bind).get_table_names():
        existing = {column['name'] for column in sa.inspect(bind).get_columns('lessons')}
        for name in ('next_action', 'source_status', 'category'):
            if name in existing:
                op.drop_column('lessons', name)
