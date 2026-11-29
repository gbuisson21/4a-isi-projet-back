from fastapi import APIRouter

from app.dependency import UserServiceDep, CurrentAdminDep
from app.models import LockInput

router = APIRouter(prefix="/api/admin/users", tags=["admin", "user"])

@router.get("", status_code=200)
def users(service: UserServiceDep, admin: CurrentAdminDep, page: int = 0, size: int = 50):
    return service.get_users(page, size)

@router.put("/{user_id}/lock", status_code=200)
def lock_user(user_id: int, lock_input: LockInput, service: UserServiceDep, admin: CurrentAdminDep):
    return service.lock_user(user_id, lock_input)