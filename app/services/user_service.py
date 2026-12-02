from fastapi import HTTPException

from app.dao.user_dao import UserDao
from app.models import LoginResponse
from app.models import UserRegister, UserLogin, UserChangePassword, RegisterResponse, UserPublic, User
from app.services.hash_service import HashService
from app.services.token_service import TokenService


class UserService:
    def __init__(self, dao: UserDao, token_service: TokenService, hash_service: HashService) -> None:
        self.__dao = dao
        self.token_service = token_service
        self.hash_service = hash_service

    def register(self, user_register: UserRegister):
        password = HashService.generate_password()
        password_hash = self.hash_service.hash(password)
        user = self.__dao.create_user(user_register, password_hash)

        return RegisterResponse(id=user.id, username=user.name, password=password)

    def login(self, user_login: UserLogin):
        user_auth = self.__dao.get_auth_by_username(user_login.username)
        if not user_auth:
            raise HTTPException(status_code=401, detail="Username or password incorrect !")

        same = self.hash_service.check_hash(user_login.password, user_auth.password_hash)
        if not same:
            raise HTTPException(status_code=401, detail="Username or password incorrect !")

        user = self.__dao.get_user_by_id(user_auth.id)
        if not user:
            raise HTTPException(status_code=401, detail="Username or password incorrect !")

        if user.locked:
            raise HTTPException(status_code=403, detail="Account locked")

        if user.admin:
            role = "admin"
        else:
            role = "user"
        token = self.token_service.create_user_token(user)
        refresh_token = self.token_service.create_refresh_token(user)

        return LoginResponse(access_token=token, refresh_token=refresh_token, role=role)

    def change_password(self, id: int, passwords: UserChangePassword):
        # check que old_password est le bon

        user = self.__dao.get_user_auth_by_id(id)

        if not user:
            raise HTTPException(status_code=401, detail="Not logged in or old_password is wrong !")

        if not (self.hash_service.check_hash(passwords.old_password, user.password_hash)):
            raise HTTPException(status_code=401, detail="Not logged in or old_password is wrong !")

        # Check si mdp > 8 et pas pareil que l'ancien
        if len(passwords.new_password) < 8 or passwords.new_password == passwords.old_password:
            raise HTTPException(status_code=400, detail="New password too short or same as the old one !")

        password_hash = self.hash_service.hash(passwords.new_password)

        self.__dao.change_password(id, password_hash)

    def get_profile(self, user: User):
        return UserPublic.from_db(user)

    def get_users(self, page: int, size: int):
        return [UserPublic.from_db(user) for user in self.__dao.list_users(page, size)]

    def set_locked(self, user_id: int, locked: bool):
        user = self.__dao.get_user_by_id(user_id)

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        if user.admin:
            raise HTTPException(status_code=400, detail="An admin account cannot be locked")

        return UserPublic.from_db(self.__dao.set_locked(user, locked))

    def refresh_token(self, user: User):
        if not user:
            raise HTTPException(status_code=401, detail="Not logged in !")

        token = self.token_service.create_user_token(user)
        refresh_token = self.token_service.create_refresh_token(user)

        if user.admin:
            role = "admin"
        else:
            role = "user"

        return LoginResponse(access_token=token, refresh_token=refresh_token, role=role)
