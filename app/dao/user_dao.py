from fastapi import HTTPException
from sqlmodel import select, Session

from app.models import User, UserRegister, UserAuth, UserPublic, LockInput


class UserDao:
    def __init__(self, session: Session):
        self.session = session

    def get_auth_by_username(self, username: str) -> UserAuth | None:
        query = select(UserAuth).where(UserAuth.username == username)
        user = self.session.exec(query).first()

        return user

    def get_user_by_id(self, id: int) -> User | None:
        query = select(User).where(User.id == id)
        user = self.session.exec(query).first()

        return user

    def get_user_auth_by_id(self, id: int) -> UserAuth | None:
        query = select(UserAuth).where(UserAuth.id == id)
        user = self.session.exec(query).first()

        return user

    def create_user(self, user_register: UserRegister, password_hash: str):
        if not self.get_auth_by_username(user_register.username):
            user = User(name=user_register.username, admin=False, locked=False)
            self.session.add(user)
            self.session.commit()
            self.session.refresh(user)

            if not user.id:
                raise HTTPException(status_code=500, detail="Internal Error !")

            user_auth = UserAuth(id=user.id, username=user_register.username, password_hash=password_hash)

            self.session.add(user_auth)
            self.session.commit()

            return user

        else:
            raise HTTPException(status_code=409, detail="Username already used !")

    def change_password(self, id: int, new_password_hash: str):
        user = self.get_user_auth_by_id(id)

        if not user:
            raise HTTPException(status_code=401, detail="Not logged in or old_password is wrong !")

        user.password_hash = new_password_hash
        self.session.add(user)
        self.session.commit()

    def list_users(self, page: int = 0, size: int = 50):
        query = (
            select(User)
            .order_by(User.id)
            .limit(size)
            .offset(page * size)
        )
        return self.session.exec(query).all()  # liste de tuples (User, UserAuth)

    def lock_user(self, user: User, lock: LockInput):
        user.locked = lock.locked
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)

        return user
