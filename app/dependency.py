from typing import Annotated

from fastapi import Depends, HTTPException
from jwt import InvalidTokenError
from sqlmodel import Session

from app.dao.menu_dao import MenuDAO
from app.dao.order_dao import OrderDao
from app.dao.planning_dao import PlanningDao
from app.dao.product_dao import ProductDao
from app.dao.user_dao import UserDao
from app.database import db
from app.models import oauth2_scheme, TokenData, User, RefreshTokenData
from app.services.hash_service import HashService
from app.services.menu_service import MenuService
from app.services.order_service import OrderService
from app.services.planning_service import PlanningService
from app.services.product_service import ProductService
from app.services.token_service import TokenService
from app.services.user_service import UserService

SessionDep = Annotated[Session, Depends(db.get_session)]


def get_menu_dao(session: SessionDep) -> MenuDAO:
    return MenuDAO(session, get_product_dao(session))


def get_menu_service(session: SessionDep) -> MenuService:
    return MenuService(get_menu_dao(session))


def get_product_dao(session: SessionDep) -> ProductDao:
    return ProductDao(session)


def get_product_service(session: SessionDep) -> ProductService:
    return ProductService(get_product_dao(session))


def get_planning_dao(session: SessionDep) -> PlanningDao:
    return PlanningDao(session, get_menu_dao(session))


def get_planning_service(session: SessionDep) -> PlanningService:
    return PlanningService(get_planning_dao(session))


def get_token_service() -> TokenService:
    return TokenService()


def get_user_dao(session: SessionDep, ) -> UserDao:
    return UserDao(session)


def get_user_service(session: SessionDep) -> UserService:
    return UserService(dao=get_user_dao(session=session), token_service=get_token_service(),
                       hash_service=get_hash_service())


def get_token_data(token: str = Depends(oauth2_scheme)) -> TokenData:
    try:
        return get_token_service().parse_user_token(token)
    except InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Token invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(session: SessionDep, token_data: TokenData = Depends(get_token_data)) -> User:
    dao = get_user_dao(session=session)
    user = dao.get_user_by_id(token_data.id)
    if not user:
        raise HTTPException(status_code=401, detail="Token invalide ou expiré",
                            headers={"WWW-Authenticate": "Bearer"}, )
    if user.locked:
        raise HTTPException(status_code=403, detail="Account locked")

    return user


def get_token_refresh_data(token: str = Depends(oauth2_scheme)) -> RefreshTokenData:
    try:
        return get_token_service().parse_refresh_token(token)
    except InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Token invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user_refresh(session: SessionDep,
                             token_data: RefreshTokenData = Depends(get_token_refresh_data)) -> User:
    dao = get_user_dao(session=session)
    user = dao.get_user_by_id(int(token_data.sub))
    if not user:
        raise HTTPException(status_code=401, detail="Token invalide ou expiré",
                            headers={"WWW-Authenticate": "Bearer"}, )
    if user.locked:
        raise HTTPException(status_code=403, detail="Account locked")

    return user


def get_current_admin(session: SessionDep, token_data: TokenData = Depends(get_token_data)) -> User:
    user = get_current_user(session=session, token_data=token_data)

    if not user.admin:
        raise HTTPException(status_code=403, detail="Not authorized")

    return user


def get_hash_service() -> HashService:
    return HashService()


def get_order_dao(session: SessionDep) -> OrderDao:
    return OrderDao(session, get_product_dao(session), get_menu_dao(session))


def get_order_service(session: SessionDep) -> OrderService:
    return OrderService(get_order_dao(session), get_product_dao(session), get_menu_dao(session), get_user_dao(session),
                        get_token_service())


MenuDAODep = Annotated[MenuDAO, Depends(get_menu_dao)]
MenuServiceDep = Annotated[MenuService, Depends(get_menu_service)]

ProductDaoDep = Annotated[ProductDao, Depends(get_product_dao)]
ProductServiceDep = Annotated[ProductService, Depends(get_product_service)]

PlanningDaoDep = Annotated[PlanningDao, Depends(get_planning_dao)]
PlanningServiceDep = Annotated[PlanningService, Depends(get_planning_service)]

TokenServiceDep = Annotated[TokenService, Depends(get_token_service)]

UserDaoDep = Annotated[UserDao, Depends(get_user_dao)]

UserServiceDep = Annotated[UserService, Depends(get_user_service)]

HashServiceDep = Annotated[HashService, Depends(get_hash_service)]

CurrentUserDep = Annotated[User, Depends(get_current_user)]
CurrentUserRefreshDep = Annotated[User, Depends(get_current_user_refresh)]
CurrentAdminDep = Annotated[User, Depends(get_current_admin)]

OrderServiceDep = Annotated[OrderService, Depends(get_order_service)]
