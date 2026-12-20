"""
Import automatique des SMS d'opérateur (Orange, MTN) envoyés par
l'application mobile Android.

Pour chaque SMS : l'IA dit s'il s'agit d'une opération d'argent (forfait
internet activé, transfert reçu, retrait, paiement…), en extrait le montant
et choisit la catégorie parmi celles du client. Si aucune ne convient, la
catégorie proposée par l'IA est créée. La transaction est ensuite ajoutée
sur le compte Mobile Money de l'opérateur.

Garde-fous :
- le montant donné par l'IA doit figurer tel quel dans le SMS ;
- les codes de confirmation (OTP) sont écartés avant tout appel à l'IA ;
- un même SMS n'est jamais traité deux fois (empreinte, voir SmsImporte) ;
- le texte du SMS n'est jamais stocké.
"""
import hashlib
import logging
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import List, Optional
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.auth.models import Client
from app.modules.budgets.models import Categorie
from app.modules.budgets.schemas import COULEURS_CATEGORIE, ICONES_CATEGORIE
from app.modules.comptes.models import CompteFinancier
from app.modules.notifications.service import creer_notification_client
from app.modules.sms.models import SmsImporte
from app.modules.transactions import service as transactions_service
from app.modules.transactions.schemas import TransactionCreate

logger = logging.getLogger(__name__)

DOUALA = ZoneInfo("Africa/Douala")
AGE_MAXIMUM = timedelta(days=30)
TYPE_NOTIFICATION = "SMS_IMPORT"

AJOUTEE = "AJOUTEE"
IGNOREE = "IGNOREE"
DEJA_TRAITE = "DEJA_TRAITE"
SOLDE_INSUFFISANT = "SOLDE_INSUFFISANT"
AUCUN_COMPTE = "AUCUN_COMPTE"
IA_INDISPONIBLE = "IA_INDISPONIBLE"

# Codes de confirmation, mots de passe : jamais envoyés à l'IA.
_MOTIF_CODE_SECRET = re.compile(
    r"\b(otp|code\s+(de\s+)?(confirmation|validation|v[ée]rification|secret)|mot\s+de\s+passe|password|pin)\b",
    re.IGNORECASE,
)

SYSTEME_ANALYSE = f"""Tu lis un SMS reçu par un client camerounais de la part de son opérateur
(Orange, MTN) ou de son service Mobile Money, et tu dis s'il décrit une opération
d'argent RÉELLEMENT effectuée sur son compte.

Opérations à retenir : forfait internet ou appels activé, achat de crédit, transfert
envoyé ou reçu, retrait, dépôt, paiement marchand, facture payée, frais.
À ignorer (est_operation = false) : publicité, promotion, offre à souscrire, rappel,
opération échouée ou annulée, opération en attente de validation, consultation de
solde, code de confirmation, message sans montant.

Réponds UNIQUEMENT en JSON :
{{
  "est_operation": true ou false,
  "type": "DEPENSE" ou "REVENU",
  "montant": nombre entier en FCFA, tel qu'il apparaît dans le SMS (le prix payé,
             frais compris s'ils sont indiqués ; pour un forfait dont seul le nom
             contient le prix, comme « Mobile Surf 500 », ce nombre),
  "description": "libellé court en français, ex. « Forfait internet Mobile Surf 500 »",
  "categorie": "nom de la catégorie",
  "icone": "une icône parmi : {', '.join(ICONES_CATEGORIE)}",
  "operateur": "ORANGE", "MTN" ou "AUTRE"
}}

Pour "categorie" : reprends EXACTEMENT le nom d'une des catégories existantes du
client si l'une convient. Sinon, propose un nom court et clair (2 à 3 mots) pour une
nouvelle catégorie, ex. « Connexion internet », « Crédit téléphone », « Frais Mobile
Money ». N'invente jamais un montant absent du SMS."""


def empreinte_sms(expediteur: str, corps: str, date_reception: datetime) -> str:
    cle = f"{expediteur.strip().lower()}|{corps.strip()}|{_en_utc(date_reception).strftime('%Y-%m-%dT%H:%M')}"
    return hashlib.sha256(cle.encode("utf-8")).hexdigest()


def _en_utc(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _sans_accents(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte) if unicodedata.category(c) != "Mn").lower().strip()


def montants_du_texte(texte: str) -> set:
    """Tous les nombres écrits dans le SMS, séparateurs de milliers compris
    (« 1 500 », « 1.500 », « 1500,00 » donnent tous 1500)."""
    nombres = set()
    for brut in re.findall(r"\d[\d\s.,\u00a0\u202f]*\d|\d", texte):
        brut = re.sub(r"[.,]\d{1,2}$", "", brut.strip())
        chiffres = re.sub(r"\D", "", brut)
        if chiffres:
            nombres.add(int(chiffres))
    return nombres


def operateur_de(expediteur: str, propose_par_ia: Optional[str]) -> str:
    nom = _sans_accents(expediteur)
    if "orange" in nom:
        return "ORANGE"
    if "mtn" in nom or "momo" in nom or "mobile money" in nom:
        return "MTN"
    return propose_par_ia if propose_par_ia in ("ORANGE", "MTN") else "AUTRE"


def _mots_cles(operateur: str) -> tuple:
    if operateur == "ORANGE":
        return ("orange", "om")
    if operateur == "MTN":
        return ("mtn", "momo", "mobile money")
    return ()


def choisir_compte(db: Session, id_client: int, operateur: str) -> Optional[CompteFinancier]:
    """Compte Mobile Money de l'opérateur (d'après le nom ou le logo du
    compte) ; à défaut, le seul compte Mobile Money du client."""
    comptes = (
        db.query(CompteFinancier)
        .filter(
            CompteFinancier.id_client == id_client,
            CompteFinancier.est_actif.is_(True),
            CompteFinancier.type == "MOBILE_MONEY",
        )
        .order_by(CompteFinancier.id_compte)
        .all()
    )
    mots = _mots_cles(operateur)
    correspondants = []
    for compte in comptes:
        texte = _sans_accents(f"{compte.nom} {compte.logo or ''}")
        mots_du_compte = set(re.findall(r"[a-z0-9]+", texte))
        if any((mot in mots_du_compte) if " " not in mot else (mot in texte) for mot in mots):
            correspondants.append(compte)
    if correspondants:
        return correspondants[0]
    return comptes[0] if len(comptes) == 1 else None


def _nom_valide(nom) -> Optional[str]:
    if not isinstance(nom, str):
        return None
    nom = " ".join(nom.split())
    if not 2 <= len(nom) <= 40 or not re.fullmatch(r"[\w\s&'’\-]+", nom):
        return None
    return nom[0].upper() + nom[1:]


def trouver_ou_creer_categorie(db: Session, id_client: int, nom: str, type_: str, icone: Optional[str]) -> Categorie:
    """Catégorie existante du même nom (sans tenir compte des accents ni des
    majuscules), réactivée si besoin ; sinon une nouvelle catégorie."""
    cible = _sans_accents(nom)
    for categorie in db.query(Categorie).filter(Categorie.id_client == id_client, Categorie.type == type_).all():
        if _sans_accents(categorie.nom) == cible:
            if not categorie.est_actif:
                categorie.est_actif = True
                db.commit()
            return categorie

    nb_existantes = db.query(Categorie).filter(Categorie.id_client == id_client).count()
    categorie = Categorie(
        id_client=id_client,
        nom=nom,
        type=type_,
        icone=icone if icone in ICONES_CATEGORIE else None,
        couleur=COULEURS_CATEGORIE[nb_existantes % len(COULEURS_CATEGORIE)],
    )
    db.add(categorie)
    try:
        db.commit()
    except IntegrityError:  # créée entre-temps par une requête concurrente
        db.rollback()
        return db.query(Categorie).filter(
            Categorie.id_client == id_client, Categorie.nom == nom, Categorie.type == type_
        ).first()
    db.refresh(categorie)
    return categorie


def analyser_avec_ia(expediteur: str, corps: str, categories: List[Categorie]) -> Optional[dict]:
    """Réponse JSON de l'IA, ou None si elle est indisponible."""
    if not settings.GROQ_API_KEY:
        return None
    from app.modules.jarvis.service import _appeler_groq

    par_type = {
        t: ", ".join(f"« {c.nom} »" for c in categories if c.type == t) or "aucune"
        for t in ("DEPENSE", "REVENU")
    }
    question = (
        f"Catégories de dépenses du client : {par_type['DEPENSE']}\n"
        f"Catégories de revenus du client : {par_type['REVENU']}\n\n"
        f"Expéditeur : {expediteur}\nSMS :\n{corps}"
    )
    try:
        reponse = _appeler_groq(SYSTEME_ANALYSE, [], question)
    except Exception as erreur:
        logger.warning("Analyse IA d'un SMS impossible : %s", erreur)
        return None
    return reponse if isinstance(reponse, dict) else None


def _enregistrer_trace(db: Session, id_client: int, empreinte: str, statut: str, id_transaction=None) -> None:
    db.add(SmsImporte(id_client=id_client, empreinte=empreinte, statut=statut, id_transaction=id_transaction))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()


def importer_un_sms(db: Session, client: Client, expediteur: str, corps: str, date_reception: datetime) -> dict:
    id_client = client.id_client
    empreinte = empreinte_sms(expediteur, corps, date_reception)

    if db.query(SmsImporte).filter(SmsImporte.id_client == id_client, SmsImporte.empreinte == empreinte).first():
        return {"statut": DEJA_TRAITE}

    if datetime.now(timezone.utc) - _en_utc(date_reception) > AGE_MAXIMUM or _MOTIF_CODE_SECRET.search(corps):
        _enregistrer_trace(db, id_client, empreinte, IGNOREE)
        return {"statut": IGNOREE}

    categories = (
        db.query(Categorie)
        .filter(Categorie.id_client == id_client, Categorie.est_actif.is_(True))
        .order_by(Categorie.nom)
        .all()
    )
    analyse = analyser_avec_ia(expediteur, corps, categories)
    if analyse is None:
        # Rien n'est tracé : le SMS sera retenté à la prochaine synchronisation.
        return {"statut": IA_INDISPONIBLE}

    type_ = analyse.get("type")
    try:
        montant = Decimal(str(analyse.get("montant")))
    except (InvalidOperation, ValueError):
        montant = None
    if (
        analyse.get("est_operation") is not True
        or type_ not in ("DEPENSE", "REVENU")
        or montant is None
        or montant <= 0
        or montant != montant.to_integral_value()
        or int(montant) not in montants_du_texte(corps)
    ):
        _enregistrer_trace(db, id_client, empreinte, IGNOREE)
        return {"statut": IGNOREE}

    operateur = operateur_de(expediteur, analyse.get("operateur"))
    compte = choisir_compte(db, id_client, operateur)
    if compte is None:
        _enregistrer_trace(db, id_client, empreinte, AUCUN_COMPTE)
        return {"statut": AUCUN_COMPTE, "montant": int(montant), "type": type_, "operateur": operateur}

    nom_categorie = _nom_valide(analyse.get("categorie")) or (
        "Autres dépenses" if type_ == "DEPENSE" else "Autres revenus"
    )
    categorie = trouver_ou_creer_categorie(db, id_client, nom_categorie, type_, analyse.get("icone"))
    categorie_creee = categorie.id_categorie not in {c.id_categorie for c in categories}

    description = analyse.get("description")
    if not isinstance(description, str) or not description.strip():
        description = nom_categorie
    description = " ".join(description.split())[:120]

    try:
        transaction = transactions_service.enregistrer_transaction(
            db,
            id_client,
            TransactionCreate(
                id_compte=compte.id_compte,
                id_categorie=categorie.id_categorie,
                montant=montant,
                type=type_,
                description=description,
                date=_en_utc(date_reception).astimezone(DOUALA).date(),
            ),
        )
    except transactions_service.SoldeInsuffisantError:
        db.rollback()
        _enregistrer_trace(db, id_client, empreinte, SOLDE_INSUFFISANT)
        return {
            "statut": SOLDE_INSUFFISANT, "montant": int(montant), "type": type_,
            "compte": compte.nom, "categorie": categorie.nom,
        }

    _enregistrer_trace(db, id_client, empreinte, AJOUTEE, transaction.id_transaction)
    return {
        "statut": AJOUTEE,
        "id_transaction": transaction.id_transaction,
        "montant": int(montant),
        "type": type_,
        "description": description,
        "compte": compte.nom,
        "categorie": categorie.nom,
        "categorie_creee": categorie_creee,
    }


def _fcfa(montant: int) -> str:
    return f"{montant:,}".replace(",", " ") + " FCFA"


def notifier(db: Session, id_client: int, resultats: List[dict]) -> None:
    """Une seule notification par synchronisation, pas une par SMS."""
    ajoutees = [r for r in resultats if r["statut"] == AJOUTEE]
    bloquees = [r for r in resultats if r["statut"] in (SOLDE_INSUFFISANT, AUCUN_COMPTE)]
    if not ajoutees and not bloquees:
        return

    if len(ajoutees) == 1:
        r = ajoutees[0]
        mot = "Dépense" if r["type"] == "DEPENSE" else "Revenu"
        titre = f"{mot} ajouté{'e' if r['type'] == 'DEPENSE' else ''} depuis un SMS"
        message = f"{r['description']} : {_fcfa(r['montant'])} en « {r['categorie']} » sur {r['compte']}."
        if r["categorie_creee"]:
            message += f" La catégorie « {r['categorie']} » a été créée."
    elif ajoutees:
        titre = f"{len(ajoutees)} opérations ajoutées depuis vos SMS"
        message = "Vérifiez-les dans vos transactions."
    else:
        titre = "Des SMS n'ont pas pu être ajoutés"
        message = ""

    if bloquees:
        raisons = []
        if any(r["statut"] == SOLDE_INSUFFISANT for r in bloquees):
            raisons.append("le solde de votre compte dans MyNkap est trop bas")
        if any(r["statut"] == AUCUN_COMPTE for r in bloquees):
            raisons.append("aucun compte Mobile Money ne correspond à l'opérateur")
        message = (message + " " if message else "") + (
            f"{len(bloquees)} opération(s) non ajoutée(s) : {' ; '.join(raisons)}."
        )

    creer_notification_client(db, id_client, TYPE_NOTIFICATION, titre, message, lien="/dashboard?tab=transactions")


def importer_sms(db: Session, client: Client, messages: List[dict]) -> List[dict]:
    resultats = []
    for message in sorted(messages, key=lambda m: _en_utc(m["date_reception"])):
        resultats.append(importer_un_sms(db, client, message["expediteur"], message["corps"], message["date_reception"]))
    notifier(db, client.id_client, resultats)
    return resultats
