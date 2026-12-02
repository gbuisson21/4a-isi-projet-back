from fastapi import APIRouter

from app.dependency import CurrentUserDep, CurrentUserRefreshDep
from app.dependency import UserServiceDep
from app.models import RegisterResponse, UserPublic, LoginResponse
from app.models import UserRegister, UserLogin, UserChangePassword

router = APIRouter(prefix="/api", tags=["public"])


@router.post("/user/register", response_model=RegisterResponse, status_code=201)
def create_user(user_register : UserRegister, service  : UserServiceDep):
    return service.register(user_register)


@router.post("/user/login")
def login_user(user_login: UserLogin, service: UserServiceDep):
    return service.login(user_login)


@router.put("/user/change-password", status_code=204)
def change_password_user(passwords: UserChangePassword, service: UserServiceDep, user: CurrentUserDep):
    if user.id:
        service.change_password(user.id, passwords)


@router.get("/user/profile", status_code=200, response_model=UserPublic)
def profile(service: UserServiceDep, user: CurrentUserDep):
    return service.get_profile(user)


@router.get("/user/refresh", status_code=200, response_model=LoginResponse)
def refresh_token(service: UserServiceDep, token: CurrentUserRefreshDep):
    return service.refresh_token(token)