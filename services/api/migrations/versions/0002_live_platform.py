"""Additive v2 integration, experiment and accounting tables; retains all v1 data."""
from alembic import op
from app.models import TenantProviderBudget, Connector, ConnectorRun, ObservationRevision, Experiment, FinancialRecord, FinancialLine
revision='0002_live_platform'
down_revision='0001_initial'
TABLES=[TenantProviderBudget, Connector, ConnectorRun, ObservationRevision, Experiment, FinancialRecord, FinancialLine]
def upgrade():
    for cls in TABLES: cls.__table__.create(op.get_bind(),checkfirst=True)
def downgrade():
    for cls in reversed(TABLES): cls.__table__.drop(op.get_bind(),checkfirst=True)
