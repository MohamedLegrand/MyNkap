from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.limiter import limiter
from app.modules.relances import service
from app.modules.relances.schemas import JetonRelanceRequest, QuestionnaireOut, ReponseQuestionnaireRequest

# Routes publiques : le questionnaire s'ouvre depuis l'e-mail de relance,
# sans connexion. Le jeton (aléatoire, 256 bits) fait office de preuve ;
# le rate limit borne toute tentative de deviner un jeton.
router = APIRouter(prefix="/retours-inactivite", tags=["Retours d'inactivité"])

_LIEN_INVALIDE = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Ce lien n'est plus valide.",
)


@router.post("/questionnaire", response_model=QuestionnaireOut)
@limiter.limit("20/minute")
def consulter_questionnaire(request: Request, payload: JetonRelanceRequest, db: Session = Depends(get_db)):
    try:
        return service.consulter_questionnaire(db, payload.token)
    except service.LienInvalideError:
        raise _LIEN_INVALIDE


@router.post("/reponse", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
def repondre_questionnaire(request: Request, payload: ReponseQuestionnaireRequest, db: Session = Depends(get_db)):
    try:
        service.repondre_questionnaire(db, payload.token, payload.raisons, payload.commentaire, payload.canal)
    except service.LienInvalideError:
        raise _LIEN_INVALIDE
    except service.RaisonNonProposeeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Une des raisons choisies n'est pas proposée dans ce questionnaire.",
        )
    except service.DejaReponduError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Vous avez déjà répondu à ce questionnaire.")


@router.post("/desinscription", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
def desactiver_relances(request: Request, payload: JetonRelanceRequest, db: Session = Depends(get_db)):
    try:
        service.desactiver_relances(db, payload.token)
    except service.LienInvalideError:
        raise _LIEN_INVALIDE
