from datetime import date

from fastapi import APIRouter

from app.dependency import PlanningServiceDep, CurrentAdminDep
from app.models import ClosureInput, ClosurePublic

router = APIRouter(prefix="/api/admin/closures", tags=["admin", "planning"])


@router.get("", response_model=list[ClosurePublic])
def list_closures(planning_service: PlanningServiceDep, admin: CurrentAdminDep, from_date: date | None = None):
    """Liste des fermetures (avec leur id, nécessaire pour les supprimer), triées par date."""
    return planning_service.list_closures(from_date)


@router.post("", response_model=ClosurePublic, status_code=201)
def create_closure(closure: ClosureInput, planning_service: PlanningServiceDep, admin: CurrentAdminDep):
    return planning_service.create_closure(closure)


@router.delete("/{closure_id}", response_model=bool, status_code=200)
def delete_closure(closure_id: int, planning_service: PlanningServiceDep, admin: CurrentAdminDep):
    return planning_service.delete_closure(closure_id)
