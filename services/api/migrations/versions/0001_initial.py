"""Initial canonical schema. This package has no prior repository migration history."""
from alembic import op
from app.db import Base
from app import models
revision = '0001_initial'
down_revision = None

def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind, tables=[t for t in Base.metadata.sorted_tables if t.name not in {'tenant_provider_budgets','connectors','connector_runs','observation_revisions','experiments','financial_records','financial_lines'}])
    if bind.dialect.name == 'postgresql':
        op.execute('CREATE EXTENSION IF NOT EXISTS vector')
        op.execute('ALTER TABLE chunks ADD COLUMN embedding_vector vector(384)')
        op.execute('CREATE INDEX chunk_cosine ON chunks USING hnsw (embedding_vector vector_cosine_ops)')

def downgrade():
    Base.metadata.drop_all(op.get_bind())
