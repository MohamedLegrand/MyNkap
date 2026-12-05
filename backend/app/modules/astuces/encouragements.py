"""
Encouragements hebdomadaires : un client qui note ses opérations
régulièrement reçoit, chaque dimanche soir, un mot pour l'encourager à
continuer. Même interrupteur que les astuces (Paramètres), même canaux :
notification dans l'application et push, jamais d'e-mail.

« Régulièrement » = des opérations saisies par le client lui-même
(transactions hors récurrences automatiques, transferts) sur au moins
JOURS_MINIMUM jours différents des 7 derniers jours.
"""
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.time import maintenant_utc
from app.modules.astuces.models import EncouragementEnvoye
from app.modules.auth.models import Client
from app.modules.notifications import service as notifications_service
from app.modules.transactions.models import Transaction, Transfert

FENETRE = timedelta(days=7)
JOURS_MINIMUM = 4
# Une semaine régulière qui suit l'encouragement de la semaine précédente
# prolonge la série (marge de deux jours si la tâche a pris du retard).
SUITE_DE_SERIE = timedelta(days=9)
LIEN = "/transactions"


@dataclass
class Bilan:
    jours_actifs: int
    nb_operations: int


def bilan_semaine(db: Session, id_client: int, maintenant=None) -> Bilan:
    maintenant = maintenant or maintenant_utc()
    debut = maintenant - FENETRE
    dates = [
        d for (d,) in db.query(Transaction.date_creation).filter(
            Transaction.id_client == id_client,
            Transaction.est_recurrente.is_(False),
            Transaction.date_creation >= debut,
        )
    ] + [
        d for (d,) in db.query(Transfert.date_creation).filter(
            Transfert.id_client == id_client, Transfert.date_creation >= debut,
        )
    ]
    return Bilan(jours_actifs=len({d.date() for d in dates}), nb_operations=len(dates))


def _serie(db: Session, id_client: int, maintenant) -> int:
    precedent = (
        db.query(EncouragementEnvoye)
        .filter(EncouragementEnvoye.id_client == id_client)
        .order_by(EncouragementEnvoye.date_envoi.desc())
        .first()
    )
    if precedent and maintenant - precedent.date_envoi <= SUITE_DE_SERIE:
        return precedent.serie + 1
    return 1


def _pluriel(n: int, mot: str) -> str:
    return f"{n} {mot}{'s' if n > 1 else ''}"


def message_pour(prenom: str, serie: int, bilan: Bilan) -> tuple[str, str]:
    """(titre, message) selon la série en cours."""
    appel = f"{prenom}, " if prenom else ""
    jours = f"{bilan.jours_actifs} jours sur 7"
    operations = _pluriel(bilan.nb_operations, "opération")
    if serie == 1:
        return (
            "Belle régularité cette semaine",
            f"{appel}vous avez noté vos opérations {jours} ({operations}). "
            "Avec cette régularité, vos soldes et vos budgets restent justes. Continuez ainsi.",
        )
    if serie % 4 == 0:
        mois = serie // 4
        titre = "Un mois de suivi régulier" if mois == 1 else f"{mois} mois de suivi régulier"
        return (
            titre,
            f"{appel}{serie} semaines d'affilée à tenir vos comptes. C'est cette discipline qui permet "
            "à MyNkap de vous montrer précisément où part votre argent. Continuez ainsi.",
        )
    if serie % 2 == 0:
        return (
            f"{serie} semaines de suite",
            f"{appel}cette semaine encore, vous avez tenu vos comptes {jours}. "
            "Vous êtes très discipliné(e) dans vos finances, continuez ainsi.",
        )
    return (
        f"{serie} semaines de suite",
        f"{appel}{operations} notées cette semaine, sur {jours}. "
        "Vos finances sont bien tenues, continuez sur cette lancée.",
    )


def envoyer_encouragements_hebdomadaires(db: Session) -> int:
    """Tâche hebdomadaire (voir worker.celery_app) ; retourne le nombre d'encouragements envoyés."""
    maintenant = maintenant_utc()
    clients = (
        db.query(Client)
        .filter(
            Client.est_actif.is_(True),
            Client.statut_compte == "ACTIF",
            Client.email_verifie.is_(True),
            Client.astuces_desactivees.is_(False),
        )
        .all()
    )
    envoyes = 0
    for client in clients:
        bilan = bilan_semaine(db, client.id_client, maintenant)
        if bilan.jours_actifs < JOURS_MINIMUM:
            continue
        serie = _serie(db, client.id_client, maintenant)
        titre, message = message_pour(client.first_name or "", serie, bilan)
        db.add(EncouragementEnvoye(
            id_client=client.id_client, serie=serie, jours_actifs=bilan.jours_actifs,
            nb_operations=bilan.nb_operations, date_envoi=maintenant,
        ))
        db.commit()
        notifications_service.creer_notification_client(db, client.id_client, "ENCOURAGEMENT", titre, message, LIEN)
        envoyes += 1
    return envoyes

