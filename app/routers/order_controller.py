from fastapi import APIRouter

from app.dependency import OrderServiceDep, CurrentUserDep
from app.models import OrderPublic, OrderInput, OrderTokenPublic, OrderStatus

router = APIRouter(prefix="/api", tags=["orders"])


@router.get("/user/orders", response_model=list[OrderPublic])
def get_user_orders(service: OrderServiceDep, user: CurrentUserDep, status: OrderStatus | None = None):
    return service.get_user_orders(user.id, status)


@router.post("/user/orders", response_model=OrderPublic)
def create_order(service: OrderServiceDep, user: CurrentUserDep, order: OrderInput):
    return service.create_order(order, user)


@router.delete("/user/orders/{order_id}", status_code=204)
def delete_order(service: OrderServiceDep, order_id: int, user: CurrentUserDep):
    return service.delete_order(order_id, user)


@router.get("/user/orders/{order_id}/token", response_model=OrderTokenPublic)
def get_token(service: OrderServiceDep, order_id: int, user: CurrentUserDep):
    return service.get_qrcode(user, order_id)