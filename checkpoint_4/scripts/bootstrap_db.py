import psycopg
from psycopg import sql
from pydantic import SecretStr

from app.core.config import BootstrapSettings

TABLES = ("alembic_version", "users", "predictions", "request_metrics")


def ensure_role(conn: psycopg.Connection, name: str, password: SecretStr) -> None:
    if name.startswith("pg_"):
        raise ValueError("Системная роль PostgreSQL недопустима")
    row = conn.execute(
        """
        SELECT rolcanlogin AND NOT (rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls)
            AND NOT EXISTS (SELECT 1 FROM pg_auth_members WHERE member = r.oid)
            AND NOT EXISTS (SELECT 1 FROM pg_database WHERE datdba = r.oid)
            AND NOT EXISTS (SELECT 1 FROM pg_namespace WHERE nspowner = r.oid)
        FROM pg_roles AS r WHERE rolname = %s
        """,
        (name,),
    ).fetchone()
    if row is not None:
        if not row[0]:
            raise RuntimeError(f"Небезопасные атрибуты существующей роли {name}")
        return
    verifier = conn.pgconn.encrypt_password(
        password.get_secret_value().encode(), name.encode(), b"scram-sha-256"
    ).decode()
    conn.execute(
        sql.SQL(
            "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            "NOREPLICATION NOBYPASSRLS PASSWORD {}"
        ).format(sql.Identifier(name), sql.Literal(verifier))
    )


def bootstrap(config: BootstrapSettings) -> None:
    with psycopg.connect(
        dbname=config.postgres_db,
        host=config.postgres_host,
        port=config.postgres_port,
        user=config.postgres_user,
        password=config.postgres_password.get_secret_value(),
        connect_timeout=5,
        options="-c search_path=pg_catalog -c lock_timeout=10000",
    ) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('credit_risk_bootstrap'))")
        ensure_role(conn, config.app_db_user, config.app_db_password)
        ensure_role(conn, config.migrator_db_user, config.migrator_db_password)
        db = sql.Identifier(config.postgres_db)
        app = sql.Identifier(config.app_db_user)
        owner = sql.Identifier(config.migrator_db_user)
        conn.execute(sql.SQL("REVOKE CREATE, TEMPORARY ON DATABASE {} FROM PUBLIC").format(db))
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}, {}").format(db, owner, app))
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        conn.execute(sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(owner))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(app))
        for table in TABLES:
            row = conn.execute(
                "SELECT tableowner FROM pg_tables WHERE schemaname='public' AND tablename=%s",
                (table,),
            ).fetchone()
            if row is None or row[0] == config.migrator_db_user:
                continue
            if row[0] != config.postgres_user:
                raise RuntimeError(f"Неожиданный владелец таблицы {table}")
            conn.execute(
                sql.SQL("ALTER TABLE public.{} OWNER TO {}").format(sql.Identifier(table), owner)
            )
        unsafe = conn.execute(
            """
            SELECT has_database_privilege(%s, current_database(), 'CREATE,TEMPORARY')
                OR has_schema_privilege(%s, 'public', 'CREATE')
            """,
            (config.app_db_user, config.app_db_user),
        ).fetchone()
        if unsafe is None or unsafe[0]:
            raise RuntimeError("Избыточные права роли API")


if __name__ == "__main__":
    bootstrap(BootstrapSettings())
