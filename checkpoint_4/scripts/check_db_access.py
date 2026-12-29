from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.config import Settings
from app.db.session import Database

ALLOWED = {
    "users": {"SELECT"},
    "predictions": {"SELECT", "INSERT", "DELETE"},
    "request_metrics": {"SELECT", "INSERT"},
    "alembic_version": {"SELECT"},
}


def check_access(conn: Connection, expected_role: str) -> None:
    role, unsafe = conn.execute(
        text("""
        SELECT current_user, rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls
            OR EXISTS (SELECT 1 FROM pg_auth_members WHERE member = r.oid)
            OR has_database_privilege(current_database(), 'CREATE,TEMPORARY')
            OR has_schema_privilege('public', 'CREATE')
        FROM pg_roles r WHERE rolname = current_user
    """)
    ).one()
    if role != expected_role or unsafe:
        raise RuntimeError("Неверная роль API или избыточные права")
    privileges = text("""
        SELECT privilege FROM unnest(ARRAY['SELECT','INSERT','DELETE','UPDATE',
            'TRUNCATE','REFERENCES','TRIGGER','MAINTAIN']) AS privilege
        WHERE has_table_privilege(:table, privilege)
    """)
    for table, expected in ALLOWED.items():
        actual = set(conn.scalars(privileges, {"table": f"public.{table}"}))
        if actual != expected:
            raise RuntimeError(f"Неверные права на {table}: {sorted(actual)}")


def main() -> None:
    config = Settings()
    db = Database(config)
    try:
        with db.engine.connect() as conn:
            check_access(conn, config.postgres_user)
        print(f"Права роли {config.postgres_user} проверены")
    finally:
        db.close()


if __name__ == "__main__":
    main()
