from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.alertes import service
from app.modules.auth.dependencies import get_current_active_client
from app.modules.auth.models import Client

router = APIRouter(prefix="/alertes-depenses", tags=["Alertes de dépenses"])


class PreferenceAlertes(BaseModel):
    actives: bool


@router.get("/preference", response_model=PreferenceAlertes)
def obtenir_preference(client: Client = Depends(get_current_active_client)):
    """Le client reçoit-il les alertes de dépenses (notification et e-mail) ?"""
    return {"actives": not client.alertes_depenses_desactivees}


@router.put("/preference", response_model=PreferenceAlertes)
def modifier_preference(
    payload: PreferenceAlertes,
    db: Session = Depends(get_db),
    client: Client = Depends(get_current_active_client),
):
    service.definir_preference(db, client, payload.actives)
    return {"actives": payload.actives}
