"""Migration-job-only creation of the least-privileged PostgreSQL runtime role."""
from . import config as C

def main():
    if not C.DATABASE_URL.startswith('postgresql'):return
    import psycopg
    from psycopg import sql
    password=C.secret('POSTGRES_APP_PASSWORD')
    if len(password)<32:raise RuntimeError('POSTGRES_APP_PASSWORD must be independently generated (32+ characters).')
    role='actionloop_runtime'
    with psycopg.connect(C.DATABASE_URL.replace('postgresql+psycopg://','postgresql://',1)) as conn:
        with conn.cursor() as cur:
            exists=cur.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(role,)).fetchone()
            statement='ALTER ROLE {} WITH LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE' if exists else 'CREATE ROLE {} WITH LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE'
            cur.execute(sql.SQL(statement).format(sql.Identifier(role),sql.Literal(password)))
            cur.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(conn.info.dbname),sql.Identifier(role)))
            cur.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(sql.Identifier(role)))
            cur.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}').format(sql.Identifier(role)))
            cur.execute(sql.SQL('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}').format(sql.Identifier(role)))
            cur.execute(sql.SQL('ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}').format(sql.Identifier(role)))
            cur.execute(sql.SQL('ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {}').format(sql.Identifier(role)))
    print('Runtime role configured without superuser, schema-creation or role-management permissions.')
if __name__=='__main__':main()
