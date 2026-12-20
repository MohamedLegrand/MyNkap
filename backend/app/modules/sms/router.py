from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.limiter import limiter
from app.modules.auth.dependencies import get_current_active_client
from app.modules.auth.models import Client
from app.modules.sms import service

router = APIRouter(prefix="/sms", tags=["Import des SMS financiers"])


class SmsEntrant(BaseModel):
    expediteur: str = Field(..., min_length=1, max_length=40)
    corps: str = Field(..., min_length=1, max_length=1000)
    date_reception: datetime


class ImportSms(BaseModel):
    messages: List[SmsEntrant] = Field(..., max_length=50)


class ResultatSms(BaseModel):
    statut: str
    id_transaction: Optional[int] = None
    montant: Optional[int] = None
    type: Optional[str] = None
    description: Optional[str] = None
    compte: Optional[str] = None
    categorie: Optional[str] = None
    categorie_creee: Optional[bool] = None
    frais: Optional[int] = None
    nature: Optional[str] = None
    fournisseur: Optional[str] = None
    vers: Optional[str] = None
    compte_especes_cree: Optional[bool] = None


@router.post("/importer", response_model=List[ResultatSms])
@limiter.limit("20/minute")
def importer(
    request: Request,
    payload: ImportSms,
    db: Session = Depends(get_db),
    client: Client = Depends(get_current_active_client),
):
    """
    SMS financiers lus sur le téléphone (Android) : opérateur, Mobile
    Money, banque… Chaque opération d'argent détectée par l'IA devient une
    transaction sur le bon compte, dans une catégorie existante ou créée
    pour l'occasion (un retrait d'espèces devient un virement vers le
    compte Espèces). Un SMS déjà traité est ignoré.
    """
    return service.importer_sms(db, client, [m.model_dump() for m in payload.messages])
