import sqlalchemy as sa
from alembic import op

revision: str = "001_initial_schema"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "request_metrics",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("method", sa.String(length=10), nullable=False),
        sa.Column("route", sa.String(length=255), nullable=False),
        sa.Column("status_code", sa.SmallInteger(), nullable=False),
        sa.Column("duration_ms", sa.Double(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("duration_ms >= 0 AND duration_ms < 'Infinity'", name="ck_duration"),
        sa.CheckConstraint("status_code BETWEEN 100 AND 599", name="ck_http_status"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_metrics_route_time", "request_metrics", ["route", "method", "started_at"], unique=False
    )
    op.create_index(
        op.f("ix_request_metrics_started_at"), "request_metrics", ["started_at"], unique=False
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('admin','analyst')", name="ck_users_role"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "predictions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("application_id", sa.BigInteger(), nullable=True),
        sa.Column("default_probability", sa.Double(), nullable=False),
        sa.Column("model_version", sa.String(length=128), nullable=False),
        sa.Column("inference_time_ms", sa.Double(), nullable=False),
        sa.Column("total_features", sa.Integer(), nullable=False),
        sa.Column("missing_features", sa.Integer(), nullable=False),
        sa.Column("fallback_categories_count", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "inference_time_ms >= 0 AND inference_time_ms < 'Infinity'", name="ck_time"
        ),
        sa.CheckConstraint("application_id >= 0", name="ck_application_id"),
        sa.CheckConstraint("default_probability BETWEEN 0 AND 1", name="ck_probability"),
        sa.CheckConstraint(
            "fallback_categories_count BETWEEN 0 AND total_features - missing_features",
            name="ck_fallback",
        ),
        sa.CheckConstraint("missing_features BETWEEN 0 AND total_features", name="ck_missing"),
        sa.CheckConstraint("total_features > 0", name="ck_total"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_predictions_application_id"), "predictions", ["application_id"], unique=False
    )
    op.create_index(
        "ix_predictions_owner_time",
        "predictions",
        ["user_id", sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
        unique=False,
    )
    op.create_index(
        "ix_predictions_time",
        "predictions",
        [sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_predictions_time", table_name="predictions")
    op.drop_index("ix_predictions_owner_time", table_name="predictions")
    op.drop_index(op.f("ix_predictions_application_id"), table_name="predictions")
    op.drop_table("predictions")
    op.drop_table("users")
    op.drop_index(op.f("ix_request_metrics_started_at"), table_name="request_metrics")
    op.drop_index("ix_metrics_route_time", table_name="request_metrics")
    op.drop_table("request_metrics")
