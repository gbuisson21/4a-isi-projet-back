from datetime import date

from fastapi import APIRouter

from app.dependency import CurrentAdminDep, OrderServiceDep
from app.models import OrderPublic, OrderCheckInput

router = APIRouter(prefix="/api/admin", tags=["admin", "orders"])


@router.get("/orders", response_model=list[OrderPublic])
def get_all_orders(service: OrderServiceDep, admin:CurrentAdminDep ,pickup_date:date | None = None, status : str | None = None, user_id:int | None = None, page: int = 0, size: int = 100):
    return service.get_all_orders(pickup_date=pickup_date, user_id=user_id, status=status, page=page, size=size)

@router.delete("/orders/{order_id}", status_code=204)
def delete_order(service: OrderServiceDep, order_id: int, admin: CurrentAdminDep):
    return service.delete_order_by_admin(order_id)


@router.post("/orders/{order_id}/check", response_model=OrderPublic)
def check_order(service: OrderServiceDep, order_id: int, check: OrderCheckInput, admin: CurrentAdminDep):
    return service.check_order(order_id, check.status)