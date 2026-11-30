from fastapi import APIRouter, Depends, HTTPException

from app.database import db
from app.models import UserRegister, UserLogin, UserChangePassword, UserPublic

from email_validator import EmailNotValidError, validate_email

from app.dependency import UserServiceDep
from app.dependency import CurrentUserDep

router = APIRouter(prefix="/api", tags=["public"])


@router.post("/user/register")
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
