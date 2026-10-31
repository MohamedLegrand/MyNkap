from datetime import datetime, timedelta
from app.core.time import maintenant_utc
from typing import List, Optional
from sqlalchemy.orm import Session

from app.modules.avis.models import Avis
from app.modules.avis.schemas import AvisPublicOut
from app.modules.auth.models import Client, Profile

# Ancienneté minimale avant la toute première invite active (un client
# inscrit depuis 2 jours n'a pas encore d'avis à donner) et durée du report
# quand il choisit "Plus tard" (un seul délai fixe, pas de choix à faire —
# voir avis.router pour les deux endpoints qui utilisent ces constantes).
ANCIENNETE_MINIMALE = timedelta(days=14)
DUREE_REPORT = timedelta(days=7)


class AvisDejaExistantError(Exception):
    """Ce client a déjà soumis un avis — un seul par client, pas de resoumission."""


def creer_avis(db: Session, id_client: int, note: int, commentaire: str) -> Avis:
    if db.query(Avis).filter(Avis.id_client == id_client).first() is not None:
        raise AvisDejaExistantError()

    avis = Avis(id_client=id_client, note=note, commentaire=commentaire, statut="EN_ATTENTE")
    db.add(avis)
    db.commit()
    db.refresh(avis)
    return avis


def obtenir_mon_avis(db: Session, id_client: int) -> Optional[Avis]:
    return db.query(Avis).filter(Avis.id_client == id_client).first()


def lister_avis_publics(db: Session, limite: int = 3) -> List[AvisPublicOut]:
    """
    Avis publiés, les plus récents en premier — consultable sans
    authentification (voir router : GET /avis/publics, même tier que
    GET /plans). L'auteur est réduit à "Prénom N." : jamais l'email ni le
    nom complet d'un client sur une page publique. Limité aux 3 avis validés
    les plus récents (triés par date de modération) pour la landing page.
    """
    resultats = (
        db.query(Avis, Client.first_name, Client.last_name, Profile.avatar)
        .join(Client, Avis.id_client == Client.id_client)
        .outerjoin(Profile, Profile.id_client == Client.id_client)
        .filter(Avis.statut == "PUBLIE")
        .order_by(Avis.date_moderation.desc())
        .limit(limite)
        .all()
    )
    return [
        AvisPublicOut(
            note=avis.note,
            commentaire=avis.commentaire,
            auteur=f"{first_name} {last_name[0].upper()}." if last_name else first_name,
            avatar=avatar,
            date_creation=avis.date_creation,
        )
        for avis, first_name, last_name, avatar in resultats
    ]


def doit_demander_avis(db: Session, client: Client) -> bool:
    """
    Faut-il proposer activement (modale automatique, pas seulement la
    bannière permanente) de laisser un avis à ce client maintenant ? Trois
    conditions cumulatives : pas encore d'avis soumis, ancienneté de compte
    suffisante, et pas de report en cours (voir reporter_avis).
    """
    if db.query(Avis).filter(Avis.id_client == client.id_client).first() is not None:
        return False

    if maintenant_utc() - client.date_creation < ANCIENNETE_MINIMALE:
        return False

    if client.prochaine_invitation_avis is not None and maintenant_utc() < client.prochaine_invitation_avis:
        return False

    return True


def reporter_avis(db: Session, client: Client) -> None:
    """
    Le client a choisi "Plus tard" (ou fermé la modale sans répondre) —
    ne rien lui redemander avant DUREE_REPORT. Ne crée aucune ligne dans
    `avis` : ce n'est pas un avis, juste une date de relance sur Client.
    """
    client.prochaine_invitation_avis = maintenant_utc() + DUREE_REPORT
    db.commit()
