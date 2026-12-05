"""
Alertes de dépenses : chaque matin, on regarde comment chaque client dépense
et on le prévient quand quelque chose dérape.

Deux signaux, tous deux calculés ici (jamais par l'IA) :
- RUPTURE : un compte de dépense va tomber à zéro avant la fin du mois au
  rythme des 30 derniers jours (voir analyse.service.projeter_rupture_solde,
  dont la notification dans l'application existe déjà à 00h15) ;
- DERAPAGE : une catégorie coûte nettement plus, depuis le début du mois,
  qu'aux mêmes dates les mois précédents.

Canaux : notification dans l'application et push pour les dérapages, et un
e-mail qui regroupe les nouvelles alertes du client, au plus un par semaine.
L'IA (le modèle de Jarvis) ne fait que rédiger le texte de l'e-mail à partir
des chiffres déjà calculés ; si elle ne répond pas, ou cite un chiffre qui
n'est pas dans les faits, on envoie un texte préparé à l'avance.

Le client coupe tout cela dans ses paramètres (alertes_depenses_desactivees).
"""
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.emails import POLICE, TEXTE, TEXTE_DOUX, VERT_CLAIR, bouton, e, entete, mise_en_page, section
from app.core.time import maintenant_utc
from app.modules.alertes.models import AlerteDepenseEnvoyee
from app.modules.analyse import service as analyse_service
from app.modules.auth.models import Client
from app.modules.notifications import service as notifications_service

logger = logging.getLogger(__name__)

TYPE_NOTIF_DERAPAGE = "ALERTE_DEPENSE"
LIEN_ANALYSE = "/dashboard?tab=analyse"
LIEN_PARAMETRES = "/dashboard?tab=settings"

# Dérapage : au moins 50 % de plus que d'habitude ET au moins 10 000 FCFA
# d'écart (sans ce plancher, 2 000 FCFA au lieu de 1 000 serait « le double »).
SEUIL_RATIO = Decimal("1.5")
SEUIL_ECART = Decimal("10000")
# Avant le 7 du mois, trop peu de jours pour comparer quoi que ce soit.
JOUR_MINIMUM = 7
NB_MOIS_COMPARAISON = 3
# Il faut au moins 2 mois avec des dépenses notées pour parler d'« habitude ».
NB_MOIS_ACTIFS_MINIMUM = 2
NB_DERAPAGES_MAX = 2
ESPACEMENT_EMAILS = timedelta(days=7)

MOIS_FR = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]


@dataclass
class Derapage:
    categorie: str
    actuel: Decimal
    habituel: Decimal

    @property
    def ecart(self) -> Decimal:
        return self.actuel - self.habituel


# --- Mise en forme ---

def montant(valeur: Decimal, devise: str = "XAF") -> str:
    """45000 -> « 45 000 FCFA » (le franc CFA s'écrit sans centimes), avec
    des espaces insécables pour que le montant ne soit jamais coupé en fin de ligne."""
    entier = int(Decimal(valeur).quantize(Decimal("1")))
    texte = f"{entier:,}".replace(",", "\u00a0")
    return f"{texte}\u00a0{'FCFA' if devise == 'XAF' else devise}"


def date_longue(d: date) -> str:
    return f"{'1er' if d.day == 1 else d.day} {MOIS_FR[d.month - 1]}"


def _comparaison(d: Derapage) -> str:
    if d.habituel > 0 and d.actuel >= d.habituel * 2:
        return "plus du double de d'habitude"
    pourcentage = int(((d.actuel / d.habituel) - 1) * 100) if d.habituel > 0 else 0
    return f"{pourcentage} % de plus que d'habitude"


# --- Détection ---

def detecter_derapages(db: Session, id_client: int, aujourdhui: Optional[date] = None) -> List[Derapage]:
    """
    Catégories qui coûtent nettement plus depuis le 1er du mois qu'aux mêmes
    dates (du 1er au même jour) des NB_MOIS_COMPARAISON mois précédents.
    La moyenne ne porte que sur les mois où le client a noté des dépenses :
    un client inscrit le mois dernier n'a pas encore d'« habitude ».
    """
    aujourdhui = aujourdhui or date.today()
    if aujourdhui.day < JOUR_MINIMUM:
        return []

    actuel = analyse_service._depenses_par_categorie(db, id_client, aujourdhui.replace(day=1), aujourdhui)
    if not actuel:
        return []

    totaux: dict = {}
    mois_actifs = 0
    for debut, fin in analyse_service._mois_precedents(aujourdhui, NB_MOIS_COMPARAISON):
        if analyse_service._total_transactions(db, id_client, "DEPENSE", debut, fin) <= 0:
            continue
        mois_actifs += 1
        fin_equivalente = min(debut + timedelta(days=aujourdhui.day - 1), fin)
        for nom, valeur in analyse_service._depenses_par_categorie(db, id_client, debut, fin_equivalente).items():
            totaux[nom] = totaux.get(nom, Decimal("0")) + valeur
    if mois_actifs < NB_MOIS_ACTIFS_MINIMUM:
        return []

    derapages = []
    for nom, valeur in actuel.items():
        habituel = totaux.get(nom, Decimal("0")) / mois_actifs
        # Catégorie nouvelle ce mois-ci : rien à comparer, pas d'alerte.
        if habituel <= 0:
            continue
        if valeur >= habituel * SEUIL_RATIO and valeur - habituel >= SEUIL_ECART:
            derapages.append(Derapage(nom, valeur, habituel.quantize(Decimal("1"))))
    derapages.sort(key=lambda d: d.ecart, reverse=True)
    return derapages[:NB_DERAPAGES_MAX]


# --- Textes ---

def faits_rupture(p: dict) -> str:
    texte = (
        f"Compte « {p['nom_compte']} » : solde {montant(p['solde'], p['devise'])}, "
        f"dépenses d'environ {montant(p['burn_quotidien'], p['devise'])} par jour sur les 30 derniers jours, "
        f"solde épuisé vers le {date_longue(p['date_rupture'])} à ce rythme."
    )
    if p.get("categorie_principale"):
        texte += f" Plus grosse dépense sur ce compte : « {p['categorie_principale']} »."
    if p.get("reduction_quotidienne", 0) > 0:
        texte += (
            f" Pour tenir jusqu'à la fin du mois, il faudrait dépenser environ "
            f"{montant(p['reduction_quotidienne'], p['devise'])} de moins par jour."
        )
    return texte


def faits_derapage(d: Derapage, aujourdhui: date) -> str:
    return (
        f"Catégorie « {d.categorie} » : {montant(d.actuel)} depuis le 1er {MOIS_FR[aujourdhui.month - 1]}, "
        f"contre {montant(d.habituel)} en moyenne aux mêmes dates les mois précédents ({_comparaison(d)})."
    )


def notification_derapage(d: Derapage, aujourdhui: date) -> Tuple[str, str]:
    return (
        f"Dépenses « {d.categorie} » : {_comparaison(d)}",
        f"Depuis le 1er {MOIS_FR[aujourdhui.month - 1]}, vous avez dépensé {montant(d.actuel)} "
        f"en « {d.categorie} », contre {montant(d.habituel)} en moyenne aux mêmes dates les mois précédents.",
    )


def texte_modele(prenom: str, ruptures: List[dict], derapages: List[Derapage]) -> dict:
    """Texte de l'e-mail quand l'IA n'est pas disponible."""
    appel = f"{prenom}, " if prenom else ""
    if ruptures:
        p = min(ruptures, key=lambda r: r["date_rupture"])
        sujet = f"Votre compte « {p['nom_compte']} » pourrait être vide vers le {date_longue(p['date_rupture'])}"
        paragraphe = (
            f"{appel}au rythme de vos dépenses des 30 derniers jours, le solde de votre compte "
            f"« {p['nom_compte']} » sera épuisé vers le {date_longue(p['date_rupture'])}, avant la fin du mois. "
            "Voici le détail et les postes sur lesquels vous pouvez agir."
        )
    else:
        d = derapages[0]
        sujet = f"Vos dépenses « {d.categorie} » : {_comparaison(d)}"
        paragraphe = (
            f"{appel}vos dépenses « {d.categorie} » atteignent {montant(d.actuel)} depuis le début du mois, "
            f"contre {montant(d.habituel)} d'habitude à la même date. Voici le détail."
        )
    return {"sujet": sujet, "titre": "Le point sur vos dépenses", "paragraphe": paragraphe}


_NOMBRE = re.compile(r"\d(?:[\d   .,]*\d)?")


def _nombres(texte: str) -> set:
    return {re.sub(r"\D", "", n) for n in _NOMBRE.findall(texte)}


SYSTEME_REDACTION = """Tu rédiges l'e-mail d'alerte de dépenses de MyNkap, une application de gestion de budget au Cameroun.
On te donne le prénom du client et des faits déjà calculés. Rédige en français, en vouvoyant le client.

Règles :
- N'utilise que les chiffres, dates et noms présents dans les faits. N'invente aucun chiffre, aucune date, aucun conseil chiffré.
- Ton calme et direct : tu informes, tu ne fais pas la morale. Pas de « attention », pas de point d'exclamation, pas de tiret long.
- Le paragraphe fait 2 ou 3 phrases : le fait le plus urgent d'abord, puis une piste concrète tirée des faits.
- Le sujet fait moins de 70 caractères et nomme le fait principal.

Réponds uniquement en JSON : {"sujet": "...", "titre": "...", "paragraphe": "..."}"""


def rediger_avec_ia(prenom: str, faits: List[str]) -> Optional[dict]:
    """Texte rédigé par l'IA, ou None (pas de clé, erreur, réponse invalide)."""
    if not settings.GROQ_API_KEY:
        return None
    from app.modules.jarvis.service import _appeler_groq

    question = f"Prénom : {prenom or 'inconnu'}\nFaits :\n" + "\n".join(f"- {f}" for f in faits)
    try:
        reponse = _appeler_groq(SYSTEME_REDACTION, [], question)
    except Exception as erreur:  # IA indisponible : le texte préparé prend le relais
        logger.warning("Rédaction IA des alertes de dépenses impossible : %s", erreur)
        return None

    champs = {cle: reponse.get(cle) if isinstance(reponse, dict) else None for cle in ("sujet", "titre", "paragraphe")}
    if not all(isinstance(v, str) and v.strip() for v in champs.values()):
        return None
    if len(champs["sujet"]) > 90 or len(champs["titre"]) > 90 or len(champs["paragraphe"]) > 600:
        return None
    texte = " ".join(champs.values())
    # Garde-fou : tout chiffre cité doit venir des faits.
    if "—" in texte or not _nombres(texte) <= _nombres(" ".join(faits)):
        return None
    return {k: v.strip() for k, v in champs.items()}


def construire_email(redaction: dict, faits: List[str]) -> str:
    base = settings.FRONTEND_URL.rstrip("/")
    lignes = "".join(
        f'<tr><td style="padding:12px 16px;font-family:{POLICE};font-size:14px;line-height:1.55;color:{TEXTE};'
        f'border-bottom:1px solid #FFFFFF;">{e(fait)}</td></tr>'
        for fait in faits
    )
    sections = (
        entete("Alerte dépenses", redaction["titre"], e(redaction["paragraphe"]))
        + section(
            f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" bgcolor="{VERT_CLAIR}" '
            f'style="background-color:{VERT_CLAIR};border-radius:12px;">{lignes}</table>',
            haut=22,
            bas=4,
        )
        + section(bouton(f"{base}{LIEN_ANALYSE}", "Voir l'analyse de mes dépenses"), haut=26, bas=34, centre=True)
    )
    pied = (
        "Vous recevez cet e-mail car les alertes de dépenses sont activées sur votre compte MyNkap.<br>"
        f'<a href="{base}{LIEN_PARAMETRES}" target="_blank" style="color:{TEXTE_DOUX};text-decoration:underline;">'
        "Désactiver ces alertes</a>"
    )
    return mise_en_page(redaction["sujet"], redaction["paragraphe"][:120], sections, pied)


def _envoyer_email(destinataire: str, sujet: str, contenu_html: str) -> bool:
    # Même envoi Brevo que le reste (et même mock autouse dans les tests).
    from app.modules.auth import services as auth_services
    return auth_services._envoyer_email_brevo(destinataire, sujet, contenu_html) is not False


# --- Tâche quotidienne ---

def _deja_signalees(db: Session, id_client: int, mois: str) -> set:
    return {
        (t, c) for t, c in db.query(AlerteDepenseEnvoyee.type, AlerteDepenseEnvoyee.cle).filter(
            AlerteDepenseEnvoyee.id_client == id_client, AlerteDepenseEnvoyee.mois == mois,
        )
    }


def _dernier_email(db: Session, id_client: int) -> Optional[datetime]:
    return db.query(func.max(AlerteDepenseEnvoyee.date_envoi)).filter(
        AlerteDepenseEnvoyee.id_client == id_client, AlerteDepenseEnvoyee.par_email.is_(True),
    ).scalar()


def envoyer_alertes_depenses(db: Session, aujourdhui: Optional[date] = None, maintenant: Optional[datetime] = None) -> int:
    """Tâche quotidienne (voir worker.celery_app) ; retourne le nombre de clients alertés."""
    aujourdhui = aujourdhui or date.today()
    maintenant = maintenant or maintenant_utc()
    mois = aujourdhui.strftime("%Y-%m")
    clients = (
        db.query(Client)
        .filter(
            Client.est_actif.is_(True),
            Client.statut_compte == "ACTIF",
            Client.email_verifie.is_(True),
            Client.alertes_depenses_desactivees.is_(False),
        )
        .all()
    )

    alertes = 0
    for client in clients:
        deja = _deja_signalees(db, client.id_client, mois)
        ruptures = [
            p for p in analyse_service.projeter_rupture_solde(db, client.id_client, aujourdhui)
            if ("RUPTURE", str(p["id_compte"])) not in deja
        ]
        derapages = [
            d for d in detecter_derapages(db, client.id_client, aujourdhui)
            if ("DERAPAGE", d.categorie) not in deja
        ]
        if not ruptures and not derapages:
            continue

        # Les ruptures ont déjà leur notification (analyse, 00h15) : seuls
        # les dérapages en reçoivent une ici.
        for d in derapages:
            titre, message = notification_derapage(d, aujourdhui)
            notifications_service.creer_notification_client(
                db, client.id_client, TYPE_NOTIF_DERAPAGE, titre, message, LIEN_ANALYSE,
            )

        par_email = False
        dernier = _dernier_email(db, client.id_client)
        if dernier is None or maintenant - dernier >= ESPACEMENT_EMAILS:
            faits = [faits_rupture(p) for p in ruptures] + [faits_derapage(d, aujourdhui) for d in derapages]
            prenom = client.first_name or ""
            redaction = rediger_avec_ia(prenom, faits) or texte_modele(prenom, ruptures, derapages)
            par_email = _envoyer_email(client.email, redaction["sujet"], construire_email(redaction, faits))

        for type_, cle in [("RUPTURE", str(p["id_compte"])) for p in ruptures] + [("DERAPAGE", d.categorie) for d in derapages]:
            db.add(AlerteDepenseEnvoyee(
                id_client=client.id_client, type=type_, cle=cle[:120], mois=mois,
                par_email=par_email, date_envoi=maintenant,
            ))
        db.commit()
        alertes += 1
    return alertes


def definir_preference(db: Session, client: Client, actives: bool) -> None:
    client.alertes_depenses_desactivees = not actives
    db.commit()
