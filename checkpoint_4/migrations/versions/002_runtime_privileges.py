from alembic import context, op

revision: str = "002_runtime_privileges"
down_revision: str | None = "001_initial_schema"
branch_labels: str | None = None
depends_on: str | None = None

TABLES = "public.users, public.predictions, public.request_metrics, public.alembic_version"


def application_role() -> str:
    name = context.config.attributes["app_db_user"]
    return op.get_context().dialect.identifier_preparer.quote_identifier(name)


def upgrade() -> None:
    role = application_role()
    op.execute(f"REVOKE ALL PRIVILEGES ON TABLE {TABLES} FROM PUBLIC, {role}")
    op.execute(f"GRANT SELECT ON TABLE {TABLES} TO {role}")
    op.execute(f"GRANT INSERT, DELETE ON TABLE public.predictions TO {role}")
    op.execute(f"GRANT INSERT ON TABLE public.request_metrics TO {role}")


def downgrade() -> None:
    op.execute(f"REVOKE ALL PRIVILEGES ON TABLE {TABLES} FROM {application_role()}")
