from app.core.config import SeedSettings
from app.core.security import passwords
from app.db.models import UserRole
from app.db.session import Database
from app.repositories.users import UserRepository


def seed(db: Database, config: SeedSettings) -> None:
    accounts = [
        (config.admin_username, config.admin_password, UserRole.ADMIN),
        (config.analyst_username, config.analyst_password, UserRole.ANALYST),
    ]
    with db.sessions.begin() as session:
        repo = UserRepository(session)
        for name, password, role in accounts:
            if repo.get_by_username(name) is None:
                repo.create(name, passwords.hash(password.get_secret_value()), role)


def main() -> None:
    config = SeedSettings()
    db = Database(config)
    try:
        seed(db, config)
    finally:
        db.close()


if __name__ == "__main__":
    main()
