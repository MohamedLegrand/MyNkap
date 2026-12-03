from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.astuces import service
from app.modules.auth.dependencies import get_current_active_client
from app.modules.auth.models import Client

router = APIRouter(prefix="/astuces", tags=["Astuces"])


class PreferenceAstuces(BaseModel):
    actives: bool


@router.get("/preference", response_model=PreferenceAstuces)
def obtenir_preference(client: Client = Depends(get_current_active_client)):
    """Le client reçoit-il les astuces « Le saviez-vous ? » ?"""
    return {"actives": not client.astuces_desactivees}


@router.put("/preference", response_model=PreferenceAstuces)
def modifier_preference(
    payload: PreferenceAstuces,
    db: Session = Depends(get_db),
    client: Client = Depends(get_current_active_client),
):
    service.definir_preference(db, client, payload.actives)
    return {"actives": payload.actives}
