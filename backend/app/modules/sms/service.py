"""
Import automatique des SMS financiers envoyés par l'application mobile
Android : opérateurs et Mobile Money (Orange, MTN, Wave…), banques (paiement
par carte, virement), tout service qui annonce un mouvement d'argent.

Pour chaque SMS : l'IA dit s'il s'agit d'une opération réellement effectuée
(forfait internet activé, paiement, transfert reçu, retrait…), en extrait le
montant, les frais et la source (compte d'où sort l'argent), et choisit la
catégorie parmi celles du client. Si aucune ne convient, la catégorie
proposée par l'IA est créée. L'opération est ensuite enregistrée sur le
compte du client qui correspond à la source :
- dépense ou revenu : une transaction dans la catégorie ;
- retrait d'espèces chez un agent ou au distributeur : un virement vers le
  compte Espèces du client, créé s'il n'existe pas (l'argent change de
  poche, il n'est pas dépensé) ;
- frais annoncés dans le SMS : une dépense séparée « Frais de transaction ».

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
from app.modules.transactions.schemas import TransactionCreate, TransfertCreate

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
LIMITE_ATTEINTE = "LIMITE_ATTEINTE"

# Chaque SMS nouveau coûte un appel à l'IA : plafond par client et par jour,
# pour qu'un compte ne puisse pas faire tourner l'IA sans fin en envoyant
# de faux SMS. Largement au-dessus d'un usage réel (quelques opérations par jour).
MAX_SMS_ANALYSES_PAR_JOUR = 150

# Codes de confirmation, mots de passe : jamais envoyés à l'IA.
_MOTIF_CODE_SECRET = re.compile(
    r"\b(otp|code\s+(de\s+)?(confirmation|validation|v[ée]rification|secret)|mot\s+de\s+passe|password|pin)\b",
    re.IGNORECASE,
)

SYSTEME_ANALYSE = f"""Tu lis un SMS reçu par un client camerounais : opérateur ou Mobile Money
(Orange Money, MTN MoMo, Wave, Moov, Airtel…), banque (paiement par carte, virement,
retrait au distributeur) ou tout autre service. Tu dis s'il décrit une opération d'argent
RÉELLEMENT effectuée sur un compte du client.

Opérations à retenir : forfait internet ou appels activé, achat de crédit, paiement
marchand ou par carte, facture payée, transfert envoyé ou reçu, retrait d'espèces, dépôt,
salaire ou virement reçu.
À ignorer (est_operation = false) : publicité, promotion, offre à souscrire, rappel,
opération échouée, refusée ou annulée, opération en attente de validation, consultation
de solde, code de confirmation, message sans montant.

Réponds UNIQUEMENT en JSON :
{{
  "est_operation": true ou false,
  "nature": "DEPENSE" (l'argent sort pour payer quelque chose ou quelqu'un),
            "REVENU" (l'argent entre),
            ou "RETRAIT_ESPECES" (le client retire du liquide chez un agent ou au distributeur),
  "montant": nombre entier, tel qu'il apparaît dans le SMS, SANS les frais (pour un
             forfait dont seul le nom contient le prix, comme « Mobile Surf 500 », ce nombre),
  "frais": nombre entier des frais indiqués dans le SMS, 0 s'il n'y en a pas,
  "description": "libellé court en français, ex. « Forfait internet Mobile Surf 500 »",
  "categorie": "nom de la catégorie",
  "icone": "une icône parmi : {', '.join(ICONES_CATEGORIE)}",
  "source_type": "MOBILE_MONEY" (Orange Money, MTN MoMo, Wave, crédit téléphonique…)
                 ou "BANCAIRE" (banque, carte bancaire),
  "fournisseur": "nom du service, ex. « Orange Money », « MTN MoMo », « Wave », « Afriland First Bank »"
}}

Pour "categorie" : reprends EXACTEMENT le nom d'une des catégories existantes du
client si l'une convient. Sinon, propose un nom court et clair (2 à 3 mots) pour une
nouvelle catégorie, ex. « Connexion internet », « Crédit téléphone », « Restaurant »,
« Retrait d'espèces ». N'invente jamais un montant absent du SMS."""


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


# Mots trop généraux pour reconnaître un compte (« Orange Money » et
# « MTN Mobile Money » partagent « money »).
_MOTS_GENERIQUES = {
    "money", "mobile", "mobilemoney", "bank", "banque", "carte", "card", "compte", "cameroun",
    "cameroon", "cm", "sa", "de", "du", "la", "le", "the", "pay", "jpg", "png", "webp", "svg", "avif",
}
# Services connus : un compte nommé d'après l'un d'eux n'est jamais choisi
# pour un SMS d'un autre (un SMS MTN ne débite pas le compte Orange Money).
_FOURNISSEURS_CONNUS = {"orange", "om", "mtn", "momo", "wave", "moov", "airtel", "yup", "eu", "ecobank", "afriland", "uba", "sgc"}
# Surnoms courants d'un même service.
_ALIAS = {"orange": {"om"}, "om": {"orange"}, "mtn": {"momo"}, "momo": {"mtn"}}


def _mots(texte: str) -> set:
    return {m for m in re.findall(r"[a-z0-9]+", _sans_accents(texte)) if len(m) >= 2} - _MOTS_GENERIQUES


def choisir_compte(
    db: Session, id_client: int, source_type: Optional[str], fournisseur: str, expediteur: str
) -> Optional[CompteFinancier]:
    """Compte du client d'où sort (ou où entre) l'argent : celui dont le nom
    ou le logo évoque le fournisseur ou l'expéditeur du SMS ; à défaut, le
    seul compte du type annoncé (Mobile Money ou bancaire)."""
    comptes = (
        db.query(CompteFinancier)
        .filter(
            CompteFinancier.id_client == id_client,
            CompteFinancier.est_actif.is_(True),
            CompteFinancier.type.in_(("MOBILE_MONEY", "BANCAIRE", "ESPECES")),
        )
        .order_by(CompteFinancier.id_compte)
        .all()
    )
    cles = _mots(f"{fournisseur} {expediteur}")
    for mot in list(cles):
        cles |= _ALIAS.get(mot, set())

    correspondants = [c for c in comptes if c.type != "ESPECES" and cles & _mots(f"{c.nom} {c.logo or ''}")]
    if source_type in ("MOBILE_MONEY", "BANCAIRE"):
        du_bon_type = [c for c in correspondants if c.type == source_type]
        correspondants = du_bon_type or correspondants
    if correspondants:
        return correspondants[0]

    du_type = [c for c in comptes if c.type == source_type]
    if len(du_type) != 1:
        return None
    autre_fournisseur = (_mots(f"{du_type[0].nom} {du_type[0].logo or ''}") & _FOURNISSEURS_CONNUS) - cles
    return None if autre_fournisseur else du_type[0]


def compte_especes(db: Session, id_client: int, devise: str) -> tuple:
    """Compte Espèces du client dans la devise du compte débité, créé s'il
    n'existe pas (solde de départ 0 : il reçoit justement le retrait).
    Renvoie (compte, créé)."""
    compte = (
        db.query(CompteFinancier)
        .filter(
            CompteFinancier.id_client == id_client,
            CompteFinancier.est_actif.is_(True),
            CompteFinancier.type == "ESPECES",
            CompteFinancier.devise == devise,
        )
        .order_by(CompteFinancier.id_compte)
        .first()
    )
    if compte is not None:
        return compte, False
    compte = CompteFinancier(id_client=id_client, nom="Espèces", type="ESPECES", devise=devise, solde=0, est_actif=True)
    db.add(compte)
    db.commit()
    db.refresh(compte)
    return compte, True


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


def _entier(valeur) -> Optional[Decimal]:
    try:
        nombre = Decimal(str(valeur))
    except (InvalidOperation, ValueError):
        return None
    if not nombre.is_finite() or nombre != nombre.to_integral_value():
        return None
    return nombre


def _ajouter_frais(db: Session, id_client: int, compte: CompteFinancier, frais: Decimal, jour: date, fournisseur: str) -> bool:
    """Frais annoncés par le SMS : dépense séparée, pour que le budget
    montre ce que coûtent réellement les opérations Mobile Money."""
    categorie = trouver_ou_creer_categorie(db, id_client, "Frais de transaction", "DEPENSE", "receipt")
    try:
        transactions_service.enregistrer_transaction(db, id_client, TransactionCreate(
            id_compte=compte.id_compte, id_categorie=categorie.id_categorie, montant=frais,
            type="DEPENSE", description=f"Frais {fournisseur}".strip()[:120], date=jour,
        ))
    except transactions_service.SoldeInsuffisantError:
        db.rollback()
        return False
    return True


def importer_un_sms(db: Session, client: Client, expediteur: str, corps: str, date_reception: datetime) -> dict:
    id_client = client.id_client
    empreinte = empreinte_sms(expediteur, corps, date_reception)

    if db.query(SmsImporte).filter(SmsImporte.id_client == id_client, SmsImporte.empreinte == empreinte).first():
        return {"statut": DEJA_TRAITE}

    if datetime.now(timezone.utc) - _en_utc(date_reception) > AGE_MAXIMUM or _MOTIF_CODE_SECRET.search(corps):
        _enregistrer_trace(db, id_client, empreinte, IGNOREE)
        return {"statut": IGNOREE}

    depuis = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
    deja_analyses = db.query(SmsImporte).filter(
        SmsImporte.id_client == id_client, SmsImporte.date_import >= depuis,
    ).count()
    if deja_analyses >= MAX_SMS_ANALYSES_PAR_JOUR:
        return {"statut": LIMITE_ATTEINTE}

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

    nature = analyse.get("nature")
    montant = _entier(analyse.get("montant"))
    frais = _entier(analyse.get("frais") or 0) or Decimal(0)
    nombres_du_sms = montants_du_texte(corps)
    if (
        analyse.get("est_operation") is not True
        or nature not in ("DEPENSE", "REVENU", "RETRAIT_ESPECES")
        or montant is None
        or montant <= 0
        or int(montant) not in nombres_du_sms
    ):
        _enregistrer_trace(db, id_client, empreinte, IGNOREE)
        return {"statut": IGNOREE}
    if frais < 0 or (frais > 0 and int(frais) not in nombres_du_sms):
        frais = Decimal(0)

    fournisseur = analyse.get("fournisseur") if isinstance(analyse.get("fournisseur"), str) else ""
    fournisseur = " ".join(fournisseur.split())[:40]
    source_type = analyse.get("source_type")
    compte = choisir_compte(db, id_client, source_type, fournisseur, expediteur)
    resume = {"montant": int(montant), "frais": int(frais), "nature": nature, "fournisseur": fournisseur or expediteur}
    if compte is None:
        _enregistrer_trace(db, id_client, empreinte, AUCUN_COMPTE)
        return {"statut": AUCUN_COMPTE, **resume}

    description = analyse.get("description")
    if not isinstance(description, str) or not description.strip():
        description = "Retrait d'espèces" if nature == "RETRAIT_ESPECES" else (fournisseur or "Opération")
    description = " ".join(description.split())[:120]
    jour = _en_utc(date_reception).astimezone(DOUALA).date()
    resume.update(description=description, compte=compte.nom)

    if nature == "RETRAIT_ESPECES":
        # Le liquide reste à soi : virement vers le compte Espèces (créé au
        # besoin), jamais une dépense.
        if not compte.est_suffisant(montant):
            _enregistrer_trace(db, id_client, empreinte, SOLDE_INSUFFISANT)
            return {"statut": SOLDE_INSUFFISANT, **resume}
        especes, especes_cree = compte_especes(db, id_client, compte.devise)
        try:
            transfert = transactions_service.executer_transfert(db, id_client, TransfertCreate(
                id_compte_source=compte.id_compte, id_compte_destination=especes.id_compte,
                montant=montant, description=description,
            ))
        except transactions_service.SoldeInsuffisantError:
            db.rollback()
            _enregistrer_trace(db, id_client, empreinte, SOLDE_INSUFFISANT)
            return {"statut": SOLDE_INSUFFISANT, **resume}
        transfert.date = jour
        db.commit()
        frais_ajoutes = frais > 0 and _ajouter_frais(db, id_client, compte, frais, jour, fournisseur)
        _enregistrer_trace(db, id_client, empreinte, AJOUTEE)
        return {
            "statut": AJOUTEE, **resume, "frais": int(frais) if frais_ajoutes else 0,
            "type": "VIREMENT", "vers": especes.nom, "compte_especes_cree": especes_cree,
            "categorie": None, "categorie_creee": False,
        }

    type_ = "REVENU" if nature == "REVENU" else "DEPENSE"
    nom_categorie = _nom_valide(analyse.get("categorie")) or (
        "Autres dépenses" if type_ == "DEPENSE" else "Autres revenus"
    )
    categorie = trouver_ou_creer_categorie(db, id_client, nom_categorie, type_, analyse.get("icone"))
    categorie_creee = categorie.id_categorie not in {c.id_categorie for c in categories}
    resume.update(type=type_, categorie=categorie.nom, categorie_creee=categorie_creee)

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
                date=jour,
            ),
        )
    except transactions_service.SoldeInsuffisantError:
        db.rollback()
        _enregistrer_trace(db, id_client, empreinte, SOLDE_INSUFFISANT)
        return {"statut": SOLDE_INSUFFISANT, **resume}

    frais_ajoutes = frais > 0 and _ajouter_frais(db, id_client, compte, frais, jour, fournisseur)
    _enregistrer_trace(db, id_client, empreinte, AJOUTEE, transaction.id_transaction)
    return {"statut": AJOUTEE, **resume, "frais": int(frais) if frais_ajoutes else 0, "id_transaction": transaction.id_transaction}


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
        if r["type"] == "VIREMENT":
            titre = "Retrait d'espèces ajouté depuis un SMS"
            message = f"{_fcfa(r['montant'])} passés de {r['compte']} à votre compte {r['vers']}."
            if r.get("compte_especes_cree"):
                message += f" Le compte « {r['vers']} » a été créé pour suivre votre liquide."
        else:
            titre = "Dépense ajoutée depuis un SMS" if r["type"] == "DEPENSE" else "Revenu ajouté depuis un SMS"
            sens = "retirés de" if r["type"] == "DEPENSE" else "ajoutés à"
            message = f"{r['description']} : {_fcfa(r['montant'])} {sens} {r['compte']}, en « {r['categorie']} »."
            if r["categorie_creee"]:
                message += f" La catégorie « {r['categorie']} » a été créée."
        if r["frais"]:
            message += f" Frais : {_fcfa(r['frais'])}."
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
            raisons.append("aucun de vos comptes ne correspond (ajoutez le compte concerné dans MyNkap)")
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
