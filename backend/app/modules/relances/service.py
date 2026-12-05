"""
Relances par e-mail des clients inscrits dont le compte est actif mais qui
n'utilisent pas MyNkap, avec un mini-questionnaire pour savoir pourquoi.

Une période d'inactivité commence à la dernière activité du client (ou à
son inscription s'il n'a jamais rien fait). Pendant une même période :
- relance 1 après 3 jours sans activité ;
- relance 2 (la dernière) après 10 jours, et au moins 7 jours après la 1 ;
- puis plus rien. Dès que le client revient, la période se termine ; s'il
  redevient inactif plus tard, un nouveau cycle repart.
Un client qui clique « ne plus recevoir ces e-mails » n'est plus jamais
relancé.

Les questions sont personnalisées selon ce que le client a réellement fait
(voir determiner_profil) et selon son plan (gratuit ou payant).
"""
import secrets
from collections import Counter
from datetime import timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time import maintenant_utc
from app.modules.auth.models import Client
from app.modules.notifications import service as notifications_service
from app.modules.notifications.models import Notification
from app.modules.relances.email import construire_html, contenu_pour
from app.modules.relances.models import RelanceInactivite
from app.modules.plans.models import Abonnement, Plan
from app.modules.relances.schemas import (
    PROFILS,
    RAISON_AUTRE,
    RAISON_PRIX_GRATUIT,
    RAISON_PRIX_PAYANT,
    RAISONS_PAR_PROFIL,
    QuestionnaireOut,
    RaisonCompteOut,
    RetourInactiviteItem,
    RetoursInactiviteResponse,
    StatsProfilOut,
    StatsRetoursOut,
)
from app.modules.transactions.models import Transaction, Transfert

DELAI_RELANCE_1 = timedelta(days=3)
DELAI_RELANCE_2 = timedelta(days=10)
ECART_MIN_ENTRE_RELANCES = timedelta(days=7)
# Au-delà, le lien du questionnaire ne fonctionne plus.
VALIDITE_LIEN = timedelta(days=60)
# Une requête authentifiée ne réécrit derniere_activite qu'au plus une fois
# par heure : pas une écriture en base à chaque appel d'API.
INTERVALLE_MAJ_ACTIVITE = timedelta(hours=1)


# Au-delà de ce nombre d'opérations saisies, le client a vraiment utilisé
# MyNkap avant de s'arrêter (sinon il a abandonné en cours de découverte).
SEUIL_USAGE_REEL = 10


class LienInvalideError(Exception):
    """Jeton inconnu ou expiré."""


class DejaReponduError(Exception):
    """Ce questionnaire a déjà reçu une réponse."""


class RaisonNonProposeeError(Exception):
    """Une raison cochée ne faisait pas partie de celles proposées."""


# --- Profil d'usage ---

def nombre_operations(db: Session, id_client: int) -> int:
    """Opérations saisies par le client lui-même — les occurrences générées
    automatiquement par une récurrence ne comptent pas (elles continuent
    de tomber même quand le client n'ouvre plus l'application)."""
    return (
        db.query(func.count(Transaction.id_transaction))
        .filter(Transaction.id_client == id_client, Transaction.est_recurrente.is_(False))
        .scalar()
        or 0
    )


def determiner_profil(nb_operations: int) -> str:
    if nb_operations == 0:
        return "JAMAIS_COMMENCE"
    if nb_operations < SEUIL_USAGE_REEL:
        return "ARRETE_TOT"
    return "ARRETE_APRES_USAGE"


def _a_un_plan_payant(db: Session, id_client: int) -> bool:
    prix = (
        db.query(Plan.prix_mensuel)
        .join(Abonnement, Abonnement.id_plan == Plan.id_plan)
        .filter(Abonnement.id_client == id_client)
        .scalar()
    )
    return bool(prix and prix > 0)


def raisons_pour(profil: str, plan_payant: bool) -> list[str]:
    raison_prix = RAISON_PRIX_PAYANT if plan_payant else RAISON_PRIX_GRATUIT
    return [*RAISONS_PAR_PROFIL[profil], raison_prix, RAISON_AUTRE]


# --- Suivi de l'activité ---

def enregistrer_activite(db: Session, client: Client) -> None:
    maintenant = maintenant_utc()
    if client.derniere_activite is not None and maintenant - client.derniere_activite < INTERVALLE_MAJ_ACTIVITE:
        return
    client.derniere_activite = maintenant
    db.commit()


# --- Envoi des relances ---

def derniere_saisie(db: Session, id_client: int):
    """Date de la dernière opération saisie par le client lui-même
    (transaction ou transfert), ou None. Se connecter sans rien enregistrer
    ne compte pas : c'est la saisie qui fait vivre MyNkap. Les occurrences
    automatiques d'une récurrence ne comptent pas non plus."""
    transaction = (
        db.query(func.max(Transaction.date_creation))
        .filter(Transaction.id_client == id_client, Transaction.est_recurrente.is_(False))
        .scalar()
    )
    transfert = db.query(func.max(Transfert.date_creation)).filter(Transfert.id_client == id_client).scalar()
    dates = [d for d in (transaction, transfert) if d is not None]
    return max(dates) if dates else None


def _debut_inactivite(db: Session, client: Client):
    """L'inactivité court depuis la dernière saisie, ou depuis l'inscription
    pour un client qui n'a encore rien saisi, même s'il se connecte."""
    return derniere_saisie(db, client.id_client) or client.date_creation


def lien_questionnaire(token: str) -> str:
    """Lien interne commun au web et au mobile (voir RetourInactivitePage
    côté web, l'écran du questionnaire côté mobile)."""
    return f"/retour?token={token}"


def _envoyer_push(db: Session, id_client: int, titre: str, message: str, lien: str) -> int:
    from app.modules.push.service import envoyer_push
    return envoyer_push(db, id_client, titre, message, lien, "RELANCE_INACTIVITE")


def _envoyer_email(destinataire: str, sujet: str, contenu_html: str) -> bool:
    # Import tardif : réutilise l'envoi Brevo existant (et son mock autouse
    # dans tests/conftest.py) sans dupliquer la configuration.
    from app.modules.auth import services as auth_services
    return auth_services._envoyer_email_brevo(destinataire, sujet, contenu_html) is not False


def numero_relance_due(db: Session, client: Client, maintenant=None) -> Optional[int]:
    """Numéro de la relance à envoyer aujourd'hui à ce client, ou None."""
    maintenant = maintenant or maintenant_utc()
    debut = _debut_inactivite(db, client)
    if debut is None:
        return None
    inactif_depuis = maintenant - debut
    relances = (
        db.query(RelanceInactivite)
        .filter(RelanceInactivite.id_client == client.id_client, RelanceInactivite.date_envoi >= debut)
        .order_by(RelanceInactivite.date_envoi)
        .all()
    )
    if not relances:
        return 1 if inactif_depuis >= DELAI_RELANCE_1 else None
    if len(relances) == 1:
        if inactif_depuis >= DELAI_RELANCE_2 and maintenant - relances[0].date_envoi >= ECART_MIN_ENTRE_RELANCES:
            return 2
    return None


def envoyer_relances_inactivite(db: Session) -> int:
    """
    Tâche quotidienne (voir worker.celery_app) : envoie les relances dues.
    Retourne le nombre d'e-mails envoyés.
    """
    maintenant = maintenant_utc()
    candidats = (
        db.query(Client)
        .filter(
            Client.est_actif.is_(True),
            Client.statut_compte == "ACTIF",
            Client.email_verifie.is_(True),
            Client.relances_desactivees.is_(False),
            # Préfiltre : inscrit depuis au moins 3 jours. Le délai réel se
            # compte depuis la dernière saisie (voir numero_relance_due).
            Client.date_creation <= maintenant - DELAI_RELANCE_1,
        )
        .all()
    )
    envoyes = 0
    for client in candidats:
        numero = numero_relance_due(db, client, maintenant)
        if numero is None:
            continue
        token = secrets.token_urlsafe(32)
        nb_operations = nombre_operations(db, client.id_client)
        profil = determiner_profil(nb_operations)
        raisons = raisons_pour(profil, _a_un_plan_payant(db, client.id_client))
        relance = RelanceInactivite(
            id_client=client.id_client, numero=numero, token=token, date_envoi=maintenant,
            profil=profil, raisons_proposees=",".join(raisons),
        )
        db.add(relance)
        # Commit AVANT l'envoi : si l'e-mail part mais que le commit échoue
        # ensuite, le client serait relancé deux fois le lendemain.
        db.commit()
        contenu = contenu_pour(
            profil, numero, client.first_name or "", nb_operations, client.date_creation,
            derniere_saisie(db, client.id_client),
        )
        lien = lien_questionnaire(token)
        canaux = []
        if _envoyer_email(client.email, contenu.sujet, construire_html(contenu, numero, token)):
            canaux.append("email")
        if _envoyer_push(db, client.id_client, contenu.sujet, contenu.message_court, lien) > 0:
            canaux.append("push")
        if not canaux:
            # Ni e-mail ni push n'est parti : la relance n'a pas eu lieu, elle
            # sera retentée à la prochaine passe quotidienne.
            db.delete(relance)
            db.commit()
            continue
        # Aussi dans l'application (cloche web, écran Notifications mobile),
        # sans second push : il vient de partir juste au-dessus.
        notifications_service.creer_notification_client(
            db, client.id_client, "RELANCE_INACTIVITE", contenu.sujet, contenu.message_court, lien, push=False,
        )
        relance.canaux = ",".join([*canaux, "app"])
        db.commit()
        envoyes += 1
    return envoyes


# --- Questionnaire public (sans connexion) ---

def _codes(valeur: Optional[str]) -> list[str]:
    return [code for code in (valeur or "").split(",") if code]


def _relance_par_jeton(db: Session, token: str) -> RelanceInactivite:
    relance = db.query(RelanceInactivite).filter(RelanceInactivite.token == token).first()
    if relance is None or maintenant_utc() - relance.date_envoi > VALIDITE_LIEN:
        raise LienInvalideError()
    return relance


def consulter_questionnaire(db: Session, token: str) -> QuestionnaireOut:
    relance = _relance_par_jeton(db, token)
    client = relance.client
    return QuestionnaireOut(
        prenom=client.first_name,
        profil=relance.profil,
        raisons=_codes(relance.raisons_proposees),
        nb_operations=nombre_operations(db, client.id_client),
        date_inscription=client.date_creation,
        derniere_activite=derniere_saisie(db, client.id_client),
        deja_repondu=relance.date_reponse is not None,
        relances_desactivees=client.relances_desactivees,
    )


def repondre_questionnaire(
    db: Session, token: str, raisons: list[str], commentaire: Optional[str], canal: str = "web"
) -> None:
    relance = _relance_par_jeton(db, token)
    if relance.date_reponse is not None:
        raise DejaReponduError()
    if not set(raisons) <= set(_codes(relance.raisons_proposees)):
        raise RaisonNonProposeeError()
    relance.raisons = ",".join(raisons)
    relance.commentaire = commentaire
    relance.date_reponse = maintenant_utc()
    relance.canal_reponse = canal
    # Répondu sur un canal = traité partout : la notification de relance
    # passe en lue sur le web comme sur le mobile.
    db.query(Notification).filter(
        Notification.id_utilisateur == relance.id_client,
        Notification.lien == lien_questionnaire(token),
    ).update({Notification.est_lue: True}, synchronize_session=False)
    db.commit()


def desactiver_relances(db: Session, token: str) -> None:
    relance = _relance_par_jeton(db, token)
    relance.client.relances_desactivees = True
    db.commit()


# --- Administration ---

def lister_retours_admin(db: Session, page: int = 1, page_size: int = 20) -> RetoursInactiviteResponse:
    relances_envoyees = db.query(func.count(RelanceInactivite.id_relance)).scalar() or 0
    clients_relances = db.query(func.count(func.distinct(RelanceInactivite.id_client))).scalar() or 0
    clients_revenus = (
        db.query(func.count(func.distinct(RelanceInactivite.id_client)))
        .join(Client, Client.id_client == RelanceInactivite.id_client)
        .filter(Client.derniere_activite > RelanceInactivite.date_envoi)
        .scalar()
        or 0
    )
    desinscriptions = (
        db.query(func.count(Client.id_client)).filter(Client.relances_desactivees.is_(True)).scalar() or 0
    )

    repondues = db.query(RelanceInactivite).filter(RelanceInactivite.date_reponse.isnot(None))
    envois_par_profil = dict(
        db.query(RelanceInactivite.profil, func.count(RelanceInactivite.id_relance))
        .group_by(RelanceInactivite.profil)
        .all()
    )
    reponses_par_profil: dict[str, Counter] = {profil: Counter() for profil in PROFILS}
    nb_reponses_par_profil: Counter = Counter()
    for profil, raisons in repondues.with_entities(RelanceInactivite.profil, RelanceInactivite.raisons):
        nb_reponses_par_profil[profil] += 1
        reponses_par_profil.setdefault(profil, Counter()).update(_codes(raisons))
    par_profil = []
    for profil in PROFILS:
        compteur = reponses_par_profil[profil]
        # Toutes les raisons proposables à ce profil (gratuit comme payant),
        # même à 0 : une raison jamais citée est aussi une information.
        codes = list(dict.fromkeys(
            [*raisons_pour(profil, False), *raisons_pour(profil, True), *compteur.keys()]
        ))
        par_raison = sorted(
            (RaisonCompteOut(raison=code, nombre=compteur.get(code, 0)) for code in codes),
            key=lambda r: r.nombre,
            reverse=True,
        )
        par_profil.append(StatsProfilOut(
            profil=profil,
            relances_envoyees=envois_par_profil.get(profil, 0),
            reponses=nb_reponses_par_profil[profil],
            par_raison=par_raison,
        ))

    total = repondues.count()
    lignes = (
        db.query(RelanceInactivite, Client)
        .join(Client, Client.id_client == RelanceInactivite.id_client)
        .filter(RelanceInactivite.date_reponse.isnot(None))
        .order_by(RelanceInactivite.date_reponse.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        RetourInactiviteItem(
            id_relance=r.id_relance,
            id_client=c.id_client,
            nom_client=f"{c.first_name} {c.last_name}".strip(),
            email_client=c.email,
            numero=r.numero,
            profil=r.profil,
            canaux=_codes(r.canaux),
            canal_reponse=r.canal_reponse,
            raisons=_codes(r.raisons),
            commentaire=r.commentaire,
            date_envoi=r.date_envoi,
            date_reponse=r.date_reponse,
            revenu=c.derniere_activite is not None and c.derniere_activite > r.date_envoi,
        )
        for r, c in lignes
    ]
    return RetoursInactiviteResponse(
        stats=StatsRetoursOut(
            relances_envoyees=relances_envoyees,
            clients_relances=clients_relances,
            reponses=total,
            clients_revenus=clients_revenus,
            desinscriptions=desinscriptions,
            par_profil=par_profil,
        ),
        total=total,
        page=page,
        page_size=page_size,
        items=items,
    )
