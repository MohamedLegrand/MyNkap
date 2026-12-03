"""
Notifications push via Firebase Cloud Messaging (API HTTP v1).

Inactif tant que FCM_PROJECT_ID et FCM_SERVICE_ACCOUNT_FILE ne sont pas
configurés : envoyer_push() renvoie alors 0 sans rien appeler — les
notifications dans l'application (cloche web, écran Notifications mobile)
fonctionnent sans Firebase.
"""
import logging
import threading
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time import maintenant_utc
from app.modules.push.models import AppareilPush

logger = logging.getLogger(__name__)

PORTEE_FCM = "https://www.googleapis.com/auth/firebase.messaging"
_verrou_identifiants = threading.Lock()
_identifiants = None


def push_configure() -> bool:
    return bool(settings.FCM_PROJECT_ID and settings.FCM_SERVICE_ACCOUNT_FILE)


def _jeton_acces() -> str:
    """Jeton OAuth du compte de service Firebase, renouvelé à l'expiration."""
    global _identifiants
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account

    with _verrou_identifiants:
        if _identifiants is None:
            _identifiants = service_account.Credentials.from_service_account_file(
                settings.FCM_SERVICE_ACCOUNT_FILE, scopes=[PORTEE_FCM]
            )
        if not _identifiants.valid:
            _identifiants.refresh(Request())
        return _identifiants.token


def _envoyer_fcm(token: str, titre: str, message: str, donnees: dict[str, str]) -> str:
    """
    Envoie à un appareil. Retourne "ok", "jeton_invalide" (application
    désinstallée : le jeton doit être oublié) ou "echec". Fonction séparée
    pour rester monkeypatchable dans les tests.
    """
    try:
        reponse = httpx.post(
            f"https://fcm.googleapis.com/v1/projects/{settings.FCM_PROJECT_ID}/messages:send",
            headers={"Authorization": f"Bearer {_jeton_acces()}"},
            json={
                "message": {
                    "token": token,
                    "notification": {"title": titre, "body": message},
                    "data": donnees,
                    "android": {"priority": "high"},
                }
            },
            timeout=10.0,
        )
    except Exception as exc:  # réseau, identifiants illisibles…
        logger.warning("FCM : échec d'envoi (%s)", exc)
        return "echec"
    if reponse.status_code == 200:
        return "ok"
    if reponse.status_code == 404 or "UNREGISTERED" in reponse.text:
        return "jeton_invalide"
    logger.warning("FCM : réponse %s %s", reponse.status_code, reponse.text[:200])
    return "echec"


def envoyer_push(
    db: Session, id_client: int, titre: str, message: str, lien: Optional[str] = None, type_: Optional[str] = None
) -> int:
    """Envoie à tous les appareils du client ; retourne le nombre d'appareils atteints."""
    if not push_configure():
        return 0
    appareils = db.query(AppareilPush).filter(AppareilPush.id_client == id_client).all()
    donnees = {k: v for k, v in {"lien": lien, "type": type_}.items() if v}
    atteints = 0
    for appareil in appareils:
        resultat = _envoyer_fcm(appareil.token, titre, message, donnees)
        if resultat == "ok":
            atteints += 1
        elif resultat == "jeton_invalide":
            db.delete(appareil)
    db.commit()
    return atteints


def enregistrer_appareil(db: Session, id_client: int, token: str, plateforme: str) -> None:
    appareil = db.query(AppareilPush).filter(AppareilPush.token == token).first()
    if appareil is None:
        appareil = AppareilPush(token=token)
        db.add(appareil)
    # Un jeton déjà connu mais relié à un autre client (téléphone partagé,
    # changement de compte) passe au client connecté.
    appareil.id_client = id_client
    appareil.plateforme = plateforme
    appareil.date_derniere_utilisation = maintenant_utc()
    db.commit()


def retirer_appareil(db: Session, id_client: int, token: str) -> None:
    db.query(AppareilPush).filter(
        AppareilPush.token == token, AppareilPush.id_client == id_client
    ).delete()
    db.commit()
