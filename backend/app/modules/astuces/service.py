"""
Astuces « Le saviez-vous ? » : une par semaine à chaque client, en
notification dans l'application et en push (jamais par e-mail). Jamais deux
fois la même, et jamais sur une fonctionnalité que le client utilise déjà.
"""
from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.time import maintenant_utc
from app.modules.astuces.catalogue import ASTUCES, Astuce
from app.modules.astuces.models import AstuceEnvoyee
from app.modules.auth.models import Client
from app.modules.notifications import service as notifications_service
from app.modules.plans.models import Abonnement, Plan
from app.modules.relances.models import RelanceInactivite

# Un nouveau client a déjà la visite guidée : pas d'astuce les premiers jours.
ANCIENNETE_MINIMALE = timedelta(days=3)
# Pas d'astuce juste après une relance d'inactivité : un message à la fois.
ECART_APRES_RELANCE = timedelta(days=2)


def _plan(db: Session, id_client: int) -> Optional[Plan]:
    return (
        db.query(Plan)
        .join(Abonnement, Abonnement.id_plan == Plan.id_plan)
        .filter(Abonnement.id_client == id_client)
        .first()
    )


def prochaine_astuce(db: Session, client: Client) -> Optional[Astuce]:
    deja_envoyees = {
        code for (code,) in db.query(AstuceEnvoyee.code).filter(AstuceEnvoyee.id_client == client.id_client)
    }
    for astuce in ASTUCES:
        if astuce.code in deja_envoyees:
            continue
        if astuce.deja_utilise and astuce.deja_utilise(db, client.id_client):
            continue
        return astuce
    return None


def message_pour(db: Session, client: Client, astuce: Astuce) -> str:
    if astuce.acces:
        plan = _plan(db, client.id_client)
        if plan is not None and not getattr(plan, astuce.acces, False):
            return f"{astuce.message} Disponible avec les offres payantes."
    return astuce.message


def envoyer_astuces_hebdomadaires(db: Session) -> int:
    """Tâche hebdomadaire (voir worker.celery_app) ; retourne le nombre d'astuces envoyées."""
    maintenant = maintenant_utc()
    clients = (
        db.query(Client)
        .filter(
            Client.est_actif.is_(True),
            Client.statut_compte == "ACTIF",
            Client.email_verifie.is_(True),
            Client.astuces_desactivees.is_(False),
            Client.date_creation <= maintenant - ANCIENNETE_MINIMALE,
        )
        .all()
    )
    envoyees = 0
    for client in clients:
        relance_recente = (
            db.query(RelanceInactivite.id_relance)
            .filter(
                RelanceInactivite.id_client == client.id_client,
                RelanceInactivite.date_envoi >= maintenant - ECART_APRES_RELANCE,
            )
            .first()
        )
        if relance_recente:
            continue
        astuce = prochaine_astuce(db, client)
        if astuce is None:
            continue
        db.add(AstuceEnvoyee(id_client=client.id_client, code=astuce.code, date_envoi=maintenant))
        db.commit()
        notifications_service.creer_notification_client(
            db, client.id_client, "ASTUCE", astuce.titre, message_pour(db, client, astuce), astuce.lien,
        )
        envoyees += 1
    return envoyees


def definir_preference(db: Session, client: Client, actives: bool) -> None:
    client.astuces_desactivees = not actives
    db.commit()
