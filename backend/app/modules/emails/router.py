from fastapi import APIRouter, HTTPException, Query, Request, Response, status

from app.core.limiter import limiter
from app.modules.emails.compte_a_rebours import generer_gif, signature_valide

# Images chargées par les messageries à l'ouverture d'un e-mail : publiques
# (aucune session), protégées par la signature de l'URL.
router = APIRouter(prefix="/emails", tags=["E-mails"])


@router.get("/compte-a-rebours.gif", include_in_schema=False)
@limiter.limit("60/minute")
def compte_a_rebours(request: Request, fin: int = Query(..., ge=0), sig: str = Query(..., max_length=64)):
    if not signature_valide(fin, sig):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image introuvable.")
    return Response(
        content=generer_gif(fin),
        media_type="image/gif",
        # Jamais en cache : le temps restant doit être recalculé à chaque
        # ouverture (Gmail passe par un proxy d'images qui respecte ces en-têtes).
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache", "Expires": "0"},
    )
