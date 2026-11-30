from fastapi import APIRouter

from app.dependency import OrderServiceDep, CurrentUserDep
from app.models import OrderPublic, OrderInput

router = APIRouter(prefix="/api", tags=["orders"])


@router.get("/user/orders", response_model=list[OrderPublic])
def get_user_orders(service: OrderServiceDep, user: CurrentUserDep):
    return service.get_user_orders(user.id)