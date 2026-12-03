from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import get_current_active_client
from app.modules.auth.models import Client
from app.modules.push import service
from app.modules.push.schemas import EnregistrerAppareilRequest, RetirerAppareilRequest

router = APIRouter(prefix="/push", tags=["Notifications push"])


@router.post("/appareils", status_code=status.HTTP_204_NO_CONTENT)
def enregistrer_appareil(
    payload: EnregistrerAppareilRequest,
    db: Session = Depends(get_db),
    client: Client = Depends(get_current_active_client),
):
    """Enregistre le jeton Firebase de ce téléphone (appelé à chaque connexion)."""
    service.enregistrer_appareil(db, client.id_client, payload.token, payload.plateforme)


@router.post("/appareils/retirer", status_code=status.HTTP_204_NO_CONTENT)
def retirer_appareil(
    payload: RetirerAppareilRequest,
    db: Session = Depends(get_db),
    client: Client = Depends(get_current_active_client),
):
    """Oublie ce téléphone (déconnexion) : il ne reçoit plus de push pour ce compte."""
    service.retirer_appareil(db, client.id_client, payload.token)
