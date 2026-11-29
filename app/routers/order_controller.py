from fastapi import APIRouter

from app.dependency import OrderServiceDep, CurrentUserDep
from app.models import OrderPublic

router = APIRouter(prefix="/api", tags=["reservations"])


@router.get("/user/reservations", response_model=list[OrderPublic])
def get_user_reservations(service: OrderServiceDep, user: CurrentUserDep):
    return service.get_user_orders(user.id)