from fastapi import APIRouter

from app.dependency import UserServiceDep, CurrentAdminDep

router = APIRouter(prefix="/api/admin/user", tags=["admin", "user"])

@router.get("/users", status_code=200)
def users(service: UserServiceDep, admin: CurrentAdminDep, page: int = 0, size: int = 50):
    return service.get_users(page, size)