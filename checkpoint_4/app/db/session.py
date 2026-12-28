from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import REVISION, DatabaseSettings
from app.db.models import Prediction, RequestMetric, User


class Database:
    def __init__(self, config: DatabaseSettings):
        self.engine = create_engine(
            config.database_url,
            pool_size=5,
            max_overflow=5,
            pool_pre_ping=True,
            pool_timeout=5,
            hide_parameters=True,
            connect_args={
                "connect_timeout": 3,
                "options": "-c timezone=UTC -c statement_timeout=15000",
            },
        )
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)

    def close(self) -> None:
        self.engine.dispose()


def schema_ready(session: Session) -> bool:
    if session.scalar(text("SELECT version_num FROM alembic_version")) != REVISION:
        return False
    for table in (User, Prediction, RequestMetric):
        session.execute(select(table).limit(0))
    return True
