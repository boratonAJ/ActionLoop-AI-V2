"""Join the reporting and competition upgrades without rewriting existing data.

Both parent revisions are published release histories. Alembic applies only the
missing branch when upgrading an existing reporting or competition installation.
"""
revision = '0005_unified_release'
down_revision = ('0003_management_reporting', '0004_dataset_onboarding')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
