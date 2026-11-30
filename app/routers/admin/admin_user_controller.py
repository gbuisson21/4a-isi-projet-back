from fastapi import APIRouter

from app.dependency import UserServiceDep, CurrentAdminDep
from app.models import UserPublic, UserLockInput

router = APIRouter(prefix="/api/admin", tags=["admin", "users"])


@router.put("/users/{user_id}/lock", response_model=UserPublic)
def lock_user(user_id: int, lock: UserLockInput, service: UserServiceDep, admin: CurrentAdminDep):
    return service.set_locked(user_id, lock.locked)