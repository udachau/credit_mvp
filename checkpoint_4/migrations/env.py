from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import MigrationSettings
from app.db.models import Prediction

metadata = Prediction.metadata
settings = MigrationSettings()
url = settings.database_url
context.config.attributes["app_db_user"] = settings.app_db_user

if context.is_offline_mode():
    context.configure(url=url, target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
