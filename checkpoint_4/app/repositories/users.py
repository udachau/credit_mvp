from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User, UserRole


class UserRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def get_by_username(self, username: str) -> User | None:
        return self.session.scalar(select(User).where(User.username == username))

    def create(self, username: str, hashed: str, role: UserRole) -> None:
        self.session.add(User(username=username, password_hash=hashed, role=role.value))
