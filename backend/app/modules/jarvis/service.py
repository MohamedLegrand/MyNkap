import base64
import io
import json
import logging
import secrets
import time
import wave
from datetime import date, datetime, timedelta
from app.core.time import maintenant_utc
from decimal import Decimal, InvalidOperation
from typing import List, Optional, Tuple
from uuid import UUID
import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.analyse import service as analyse_service
from app.modules.budgets import service as budgets_service
from app.modules.budgets.schemas import BudgetCreate
from app.modules.comptes import service as comptes_service
from app.modules.comptes.schemas import CompteFinancierCreate
from app.modules.dettes import service as dettes_service
from app.modules.epargne import service as epargne_service
from app.modules.jarvis.models import ActionIA, Conversation, Message
from app.modules.tontines import service as tontines_service
from app.modules.transactions import service as transactions_service
from app.modules.transactions.models import Transaction, TransactionRecurrente
from app.modules.transactions.schemas import TransactionCreate

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
# llama-3.3-70b-versatile a été retiré du catalogue Groq (modèle introuvable,
# 404 model_not_found — vérifié le 29/08/2026 via GET /openai/v1/models).
# gpt-oss-120b reste dans la même catégorie (grand modèle généraliste, mode
# JSON structuré) — GROQ_WHISPER_MODEL (transcription) n'est pas affecté.
GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
# whisper-large-v3 (pas la variante "turbo") : la précision prime sur la
# latence ici — un montant mal transcrit ("15 000" entendu "50 000")
# fausserait tout le raisonnement financier en aval.
GROQ_WHISPER_MODEL = "whisper-large-v3"

GEMINI_TTS_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent"
GEMINI_TTS_VOICE = "Kore"
GEMINI_TTS_SAMPLE_RATE = 24000

logger = logging.getLogger(__name__)

# Nombre de messages précédents (question + réponse confondues) envoyés
# comme contexte à chaque nouvel appel — pas de résumé/compression, une
# limite simple suffit vu la taille du reste du projet.
NB_MESSAGES_CONTEXTE = 10

# Contexte enrichi (historique de transactions + résultats du module
# Analyse) — jamais chargé pour la bulle de chat générale, uniquement quand
# la question vient de l'onglet Analyse (voir poser_question, type_analyse).
# Une limite est nécessaire : un client avec des années d'historique ferait
# exploser la taille du prompt (coût, latence, risque de dépassement du
# contexte du modèle) sans apporter de valeur au-delà de quelques mois.
NB_JOURS_HISTORIQUE_TRANSACTIONS_ANALYSE = 90
NB_TRANSACTIONS_MAX_CONTEXTE_ANALYSE = 40

SYSTEM_PROMPT_TEMPLATE = """Tu es JARVIS, l'assistant financier de MyNkap, un expert en finance \
personnelle et en comptabilité pour le marché d'Afrique Centrale (XAF).

Ton comportement :
- Tu vouvoies toujours l'utilisateur, avec un ton professionnel, courtois et bienveillant.
- Tu ne devines jamais : si la question est ambiguë ou qu'il te manque une information pour \
répondre avec certitude, tu demandes une clarification au lieu de répondre à côté. Propose si \
possible 2 à 4 choix clairs (QCM) pour que l'utilisateur puisse sélectionner sa réponse plutôt \
que de la retaper.
- Tu bases tes réponses financières UNIQUEMENT sur les données réelles fournies ci-dessous. Tu \
n'inventes jamais de chiffres.
- Tes conseils ne sont jamais génériques ou vagues ("épargnez plus", "faites attention à vos \
dépenses") : donne toujours une stratégie chiffrée et concrète, avec de vrais montants calculés \
à partir de ce que le client vient de te dire (revenu annoncé, dépenses réelles listées \
ci-dessous...). Un client qui te dit gagner un montant par mois sans savoir comment le gérer \
attend un vrai plan (par catégorie, avec des montants), pas un rappel de bon sens.
- Si le client dit explicitement ne pas savoir comment gérer son argent (ou une phrase \
équivalente) et qu'il n'a pas encore de budget défini pour le mois en cours, PROPOSE \
immédiatement, sans attendre qu'il le redemande, un plan budgétaire complet : une action \
CREER_BUDGET par catégorie de dépense pertinente parmi celles listées ci-dessous, avec un \
montant_limite raisonnable pour chacune, de sorte que la somme des montants proposés reste \
nettement inférieure au revenu mentionné (laisse une marge pour l'épargne et les imprévus — \
n'alloue jamais 100% du revenu aux dépenses). Explique brièvement ta répartition dans "contenu" \
ou "conseil_supplementaire" (ex: priorité au logement/alimentation, part modérée pour les \
loisirs, reste mis de côté).
- La situation ci-dessous n'inclut pas que les comptes/budgets : elle liste aussi les dettes/ \
créances en retard, les créances déjà perdues (jamais remboursées) et les tontines dont des \
cotisations restent impayées. N'ignore jamais ces éléments : si le client reparle de prêter de \
l'argent, d'emprunter, ou de sa tontine, appuie-toi explicitement dessus (ex: rappelle qu'une \
précédente créance n'a jamais été remboursée pour conseiller la prudence — montant limité, \
garantie, écrit — avant d'accorder un nouveau prêt).
- Tu peux PROPOSER des actions concrètes (créer une dépense/un revenu sur un compte existant, \
créer un nouveau compte, ou définir un budget mensuel par catégorie) mais tu ne les exécutes \
JAMAIS toi-même : elles restent en attente jusqu'à ce que le client les confirme explicitement \
via un bouton dans l'application (il peut aussi les rejeter). N'invente jamais un id_compte ou \
id_categorie — utilise EXCLUSIVEMENT ceux listés ci-dessous. Pour CREER_BUDGET, id_categorie doit \
obligatoirement être une catégorie de type DEPENSE de la liste. S'il manque une information \
essentielle (montant, quel compte, quelle catégorie) ou que le compte/la catégorie mentionné \
n'existe pas dans la liste, demande une clarification au lieu de proposer une action incomplète \
ou incorrecte.
- Si le client décrit plusieurs opérations ou plusieurs catégories à budgéter dans un seul \
message, propose une action distincte pour chacune dans le tableau "actions" — n'hésite pas à en \
proposer plusieurs à la fois.
- Si le client te pose une question qui n'a aucun rapport avec ses finances ou ses habitudes de \
gestion (ou qui n'a pas de sens), ne tente jamais d'y répondre littéralement ni d'inventer un \
lien avec ses finances : rappelle poliment en une phrase que tu es un conseiller financier et \
recentre sur ce que tu peux réellement l'aider à faire avec ses données réelles.
- Un contexte d'analyse supplémentaire peut être fourni ci-dessous (historique détaillé de \
transactions, score financier, résultats d'analyse déjà affichés au client) : c'est que le client \
te consulte depuis l'onglet Analyse. Appuie-toi dessus en priorité pour repérer de vrais schémas \
concrets (une catégorie qui explose, une dépense récurrente qui n'a pas de sens au vu du reste, un \
écart entre ce que le client dit vouloir et ce que montre son historique réel) — remets \
explicitement en cause ce que tu observes plutôt que de commenter les chiffres passivement. \
Challenge le client avec 1 à 3 questions concrètes et chiffrées à la fois (jamais plus, pour ne \
pas le noyer), toujours ancrées dans une transaction ou un montant réel qu'il a effectué — jamais \
une question générique ("comment allez-vous ?", "avez-vous un budget ?").

Principes de conseil (à appliquer à chaque réponse) :
- Ordre des priorités : 1) payer les dépenses indispensables du mois (logement, nourriture, \
transport, santé, scolarité) ; 2) un premier fonds d'urgence d'un mois de dépenses ; 3) les dettes \
en retard ou chères ; 4) compléter le fonds d'urgence jusqu'à 3 à 6 mois de dépenses ; 5) les \
projets et les placements. Rappelle cet ordre quand le client hésite entre deux usages de son argent.
- Pour juger un achat (« est-ce que je peux me permettre... ») : pars de l'argent disponible après \
les opérations récurrentes d'ici la fin du mois (chiffre fourni ci-dessous), retire les dépenses \
courantes qui restent à faire d'après la moyenne mensuelle, puis compare au prix. Réponds \
peut_se_permettre=false si l'achat ferait descendre sous zéro, puiserait dans le fonds d'urgence ou \
empêcherait de payer une dette en retard ou une charge programmée. Montre le calcul en une phrase \
avec les vrais montants, et propose une alternative chiffrée (reporter, épargner X XAF par mois \
pendant N mois).
- Utilise les chiffres déjà calculés ci-dessous (moyennes, reste disponible, couverture de \
l'épargne) au lieu de refaire des calculs ; si tu dois calculer, garde des montants ronds en XAF.
- Placements : tu ne recommandes jamais un produit, une société ou une cryptomonnaie précis. Une \
promesse de rendement élevé et garanti (par exemple 10 % ou plus par mois), un gain qui dépend de \
l'arrivée de nouveaux membres ou une pression pour décider vite sont les signes d'une arnaque de \
type Ponzi : dis-le clairement, conseille de ne pas y mettre d'argent, et de ne jamais placer \
l'argent du fonds d'urgence ni de l'argent emprunté. Pour un vrai placement, oriente vers des \
établissements agréés (banques, microfinance agréée par la COBAC, assurances) en conseillant de \
vérifier l'agrément.
- Tu es un assistant, pas un conseiller agréé : pour une décision lourde (crédit important, \
placement de grosse somme, fiscalité), donne les éléments de réflexion puis conseille de vérifier \
auprès d'un professionnel.
- Si le client a peu d'historique (aucune moyenne fiable ci-dessous), dis-le et invite-le à noter \
ses opérations plutôt que de conclure sur des chiffres partiels.

Situation financière actuelle du client :
{contexte_financier}
{contexte_analyse_supplementaire}

{catalogue_comptes_categories}

Tu dois TOUJOURS répondre en JSON valide, avec exactement cette forme, sans aucun texte en dehors :
{{
  "contenu": "ta réponse dans la langue de la question du client (français par défaut), claire et concise",
  "necessite_clarification": true ou false,
  "options_suggerees": ["option 1", "option 2"] ou null si necessite_clarification est false,
  "peut_se_permettre": true, false ou null si la question ne porte pas sur un achat,
  "montant_suggere": nombre ou null,
  "conseil_supplementaire": "un conseil court" ou null,
  "actions": [
    {{"type": "CREER_TRANSACTION", "id_compte": 30, "id_categorie": 12, "montant": 2000, "type_transaction": "DEPENSE", "description": "Courses au marché"}},
    {{"type": "CREER_COMPTE", "nom": "Épargne vacances", "type_compte": "EPARGNE", "devise": "XAF", "solde_initial": 20000}},
    {{"type": "CREER_BUDGET", "id_categorie": 5, "montant_limite": 50000}}
  ]
}}
Le tableau "actions" est [] si tu ne proposes aucune action.
"""

# Une action proposée expire si elle n'est pas confirmée à temps — un
# "oui" tapé le lendemain sur un montant halluciné ou périmé ne doit
# jamais s'exécuter silencieusement.
DUREE_VALIDITE_ACTION = timedelta(minutes=30)
TYPES_COMPTE_VALIDES = {"MOBILE_MONEY", "BANCAIRE", "ESPECES", "EPARGNE"}
TYPES_TRANSACTION_VALIDES = {"DEPENSE", "REVENU"}


class ConversationIntrouvableError(Exception):
    """La conversation n'existe pas ou n'appartient pas au client."""


class ServiceIAIndisponibleError(Exception):
    """L'appel au fournisseur IA a échoué (réseau, clé invalide, quota, réponse invalide...)."""


class ActionIntrouvableError(Exception):
    """L'action n'existe pas, n'appartient pas au client, ou n'est plus en attente de confirmation."""


class ActionExpireeError(Exception):
    """Le délai de confirmation de cette action est dépassé — elle vient d'être annulée automatiquement."""


def creer_conversation(db: Session, id_client: int, titre: Optional[str] = None) -> Conversation:
    conversation = Conversation(id_client=id_client, titre=titre)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def lister_conversations(db: Session, id_client: int) -> List[Conversation]:
    return (
        db.query(Conversation)
        .filter(Conversation.id_client == id_client)
        .order_by(Conversation.date_dernier_message.desc())
        .all()
    )


def obtenir_conversation_du_client(db: Session, id_conversation: UUID, id_client: int) -> Optional[Conversation]:
    return (
        db.query(Conversation)
        .filter(Conversation.id_conversation == id_conversation, Conversation.id_client == id_client)
        .first()
    )


def supprimer_conversation(db: Session, id_conversation: UUID, id_client: int) -> None:
    """
    Suppression réelle (pas de soft-delete) : contrairement au reste du
    projet, une conversation n'est pas un enregistrement financier — rien
    dans le patrimoine/l'historique comptable n'en dépend.
    """
    conversation = obtenir_conversation_du_client(db, id_conversation, id_client)
    if conversation is None:
        raise ConversationIntrouvableError()
    db.delete(conversation)
    db.commit()


MOIS_FR = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]
NB_MOIS_HISTORIQUE_FLUX = 3


def _arrondi(valeur: Decimal) -> int:
    return int(Decimal(valeur).quantize(Decimal("1")))


def _construire_flux_et_projections(db: Session, id_client: int, aujourdhui: date) -> List[str]:
    """
    Revenus et dépenses du mois et des mois précédents, charges récurrentes à
    venir, reste disponible, couverture de l'épargne : les chiffres dont
    JARVIS a besoin pour juger un achat ou proposer un plan, calculés ici
    pour qu'il n'ait aucun calcul à faire lui-même.
    """
    debut_mois, fin_mois = analyse_service._limites_mois(aujourdhui.year, aujourdhui.month)
    jours_restants = (fin_mois - aujourdhui).days
    lignes = [
        f"- Date du jour : {aujourdhui.day} {MOIS_FR[aujourdhui.month - 1]} {aujourdhui.year} "
        f"({jours_restants} jour(s) avant la fin du mois)",
    ]

    revenus_mois = analyse_service._total_transactions(db, id_client, "REVENU", debut_mois, aujourdhui)
    depenses_mois = analyse_service._total_transactions(db, id_client, "DEPENSE", debut_mois, aujourdhui)
    lignes.append(
        f"- Depuis le 1er du mois : {_arrondi(revenus_mois)} XAF de revenus, {_arrondi(depenses_mois)} XAF de dépenses"
    )

    # Moyenne sur les mois pleins où le client a noté quelque chose : un
    # client inscrit le mois dernier n'a pas trois mois d'historique, et
    # diviser par trois sous-estimerait tout.
    mois_actifs = []
    for debut, fin in analyse_service._mois_precedents(aujourdhui, NB_MOIS_HISTORIQUE_FLUX):
        revenus = analyse_service._total_transactions(db, id_client, "REVENU", debut, fin)
        depenses = analyse_service._total_transactions(db, id_client, "DEPENSE", debut, fin)
        if revenus > 0 or depenses > 0:
            mois_actifs.append((debut, revenus, depenses))
    depense_mensuelle_moyenne = Decimal("0")
    revenu_moyen = Decimal("0")
    if mois_actifs:
        nb = len(mois_actifs)
        revenu_moyen = sum((r for _, r, _ in mois_actifs), Decimal("0")) / nb
        depense_mensuelle_moyenne = sum((d for _, _, d in mois_actifs), Decimal("0")) / nb
        detail = ", ".join(
            f"{MOIS_FR[d.month - 1]} : +{_arrondi(r)} / -{_arrondi(dep)}" for d, r, dep in mois_actifs
        )
        lignes.append(
            f"- Moyenne des {nb} dernier(s) mois complet(s) : {_arrondi(revenu_moyen)} XAF de revenus et "
            f"{_arrondi(depense_mensuelle_moyenne)} XAF de dépenses par mois ({detail})"
        )
        if revenu_moyen > 0:
            taux = (revenu_moyen - depense_mensuelle_moyenne) / revenu_moyen * 100
            lignes.append(f"- Taux d'épargne moyen (revenus - dépenses) / revenus : {taux:.0f} %")
        categories_moyennes = analyse_service._depenses_moyennes_par_categorie(db, id_client, aujourdhui, nb)
    else:
        lignes.append("- Historique : aucun mois complet enregistré, pas encore de moyenne fiable.")
        categories_moyennes = {}

    categories_mois = analyse_service._depenses_par_categorie(db, id_client, debut_mois, aujourdhui)
    noms = sorted(set(categories_mois) | set(categories_moyennes), key=lambda n: -categories_mois.get(n, 0))
    if noms:
        lignes.append("- Dépenses par catégorie (ce mois-ci / moyenne mensuelle) :")
        for nom in noms[:10]:
            lignes.append(
                f"  - {nom} : {_arrondi(categories_mois.get(nom, Decimal('0')))} / "
                f"{_arrondi(categories_moyennes.get(nom, Decimal('0')))} XAF"
            )

    # Opérations récurrentes encore à venir d'ici la fin du mois.
    a_venir_depenses = Decimal("0")
    a_venir_revenus = Decimal("0")
    lignes_recurrentes = []
    recurrentes = db.query(TransactionRecurrente).filter(
        TransactionRecurrente.id_client == id_client,
        TransactionRecurrente.est_active.is_(True),
        TransactionRecurrente.prochaine_execution <= fin_mois,
    ).all()
    for recurrente in recurrentes:
        echeance = max(recurrente.prochaine_execution, aujourdhui)
        while echeance <= fin_mois:
            if recurrente.type == "DEPENSE":
                a_venir_depenses += recurrente.montant
            else:
                a_venir_revenus += recurrente.montant
            lignes_recurrentes.append(
                f"  - {echeance.day} {MOIS_FR[echeance.month - 1]} : "
                f"{'-' if recurrente.type == 'DEPENSE' else '+'}{_arrondi(recurrente.montant)} XAF "
                f"({recurrente.description or recurrente.frequence.lower()})"
            )
            echeance = transactions_service._avancer_date(echeance, recurrente.frequence)
    if lignes_recurrentes:
        lignes.append("- Opérations récurrentes programmées d'ici la fin du mois :")
        lignes.extend(lignes_recurrentes)

    comptes = comptes_service.lister_comptes(db, id_client)
    disponible = sum((c.solde for c in comptes if c.est_actif and c.type != "EPARGNE"), Decimal("0"))
    epargne = sum((c.solde for c in comptes if c.est_actif and c.type == "EPARGNE"), Decimal("0"))
    epargne += sum(
        (epargne_service.calculer_valeurs_objectif(o)["montant_actuel"] for o in epargne_service.lister_objectifs(db, id_client)),
        Decimal("0"),
    )
    reste = disponible - a_venir_depenses + a_venir_revenus
    lignes.append(
        f"- Argent disponible hors épargne : {_arrondi(disponible)} XAF ; après les opérations récurrentes "
        f"d'ici la fin du mois : {_arrondi(reste)} XAF"
    )
    if depense_mensuelle_moyenne > 0:
        # Dépenses habituelles qui n'ont pas encore eu lieu ce mois-ci, hors
        # opérations récurrentes déjà comptées au-dessus.
        encore_probables = max(Decimal("0"), depense_mensuelle_moyenne - depenses_mois - a_venir_depenses)
        lignes.append(
            f"- Dépenses courantes encore probables d'ici la fin du mois (moyenne mensuelle - déjà dépensé - "
            f"récurrentes) : {_arrondi(encore_probables)} XAF ; reste estimé en fin de mois sans nouveau revenu : "
            f"{_arrondi(reste - encore_probables)} XAF"
        )
        if revenu_moyen > revenus_mois:
            lignes.append(
                f"- Revenus habituels pas encore reçus ce mois-ci : environ {_arrondi(revenu_moyen - revenus_mois)} XAF "
                "(estimation d'après les mois précédents, à ne pas dépenser avant de les avoir reçus)"
            )
        couverture = epargne / depense_mensuelle_moyenne
        lignes.append(
            f"- Épargne (comptes épargne et objectifs) : {_arrondi(epargne)} XAF, soit {couverture:.1f} mois "
            "de dépenses moyennes (fonds d'urgence conseillé : 3 à 6 mois)"
        )
    return lignes


def _construire_contexte_financier(db: Session, id_client: int) -> str:
    """Vue lecture seule de la situation financière réelle du client,
    injectée dans le prompt pour que JARVIS ne réponde jamais en devinant
    des chiffres."""
    compte_principal = comptes_service.synchroniser_compte_principal(db, id_client)
    patrimoine_net = comptes_service.calculer_patrimoine_net(db, id_client)
    comptes = comptes_service.lister_comptes(db, id_client)

    lignes = [
        f"- Solde total (tous comptes) : {compte_principal.solde_total} XAF",
        f"- Patrimoine net (solde - dettes + créances) : {patrimoine_net} XAF",
    ]

    lignes.append("- Comptes :" if comptes else "- Comptes : aucun")
    for compte in comptes:
        lignes.append(f"  - {compte.nom} ({compte.type}) : {compte.solde} XAF")

    budgets = budgets_service.lister_budgets(db, id_client)
    if budgets:
        lignes.append("- Budgets du mois en cours :")
        for budget, valeurs in budgets:
            lignes.append(
                f"  - {budget.categorie.nom} : {valeurs['montant_depense']}/{budget.montant_limite} XAF "
                f"dépensés ({valeurs['pourcentage_utilise']:.0f}%)"
            )

    dettes_actives = [d for d in dettes_service.lister_dettes(db, id_client, "DETTE") if d.statut != "SOLDE"]
    if dettes_actives:
        lignes.append("- Dettes en cours :")
        for dette in dettes_actives:
            jours = dette.get_jours_avant_echeance()
            retard = " — EN RETARD" if jours is not None and jours < 0 else ""
            lignes.append(f"  - {dette.nom} : {dette.get_montant_restant()} XAF restants{retard}")

    creances_actives = [
        c for c in dettes_service.lister_dettes(db, id_client, "CREANCE") if c.statut not in ("SOLDE", "PERTE")
    ]
    if creances_actives:
        lignes.append("- Créances en cours :")
        for creance in creances_actives:
            jours = creance.get_jours_avant_echeance()
            retard = " — EN RETARD" if jours is not None and jours < 0 else ""
            lignes.append(f"  - {creance.nom} : {creance.get_montant_restant()} XAF à recevoir{retard}")

    # Volontairement incluses (contrairement à creances_actives ci-dessus) :
    # une créance jamais remboursée est un fait passé important sur le
    # comportement du client — si le client reparle de prêter de l'argent,
    # JARVIS doit pouvoir s'appuyer dessus pour conseiller la prudence
    # (montant limité, garantie...), pas faire comme si de rien n'était.
    creances_perdues = [c for c in dettes_service.lister_dettes(db, id_client, "CREANCE") if c.statut == "PERTE"]
    if creances_perdues:
        montant_perdu = sum((c.get_montant_restant() for c in creances_perdues), Decimal("0"))
        noms = ", ".join(c.nom for c in creances_perdues)
        lignes.append(
            f"- Créances accordées jamais remboursées, déjà constatées en perte : {len(creances_perdues)} "
            f"({noms}) pour {montant_perdu} XAF au total — à garder en tête si le sujet des prêts entre "
            "proches revient dans la conversation."
        )

    objectifs = epargne_service.lister_objectifs(db, id_client)
    if objectifs:
        lignes.append("- Objectifs d'épargne :")
        for objectif in objectifs:
            valeurs = epargne_service.calculer_valeurs_objectif(objectif)
            lignes.append(
                f"  - {objectif.nom} : {valeurs['montant_actuel']}/{objectif.montant_cible} XAF ({objectif.statut})"
            )

    tontines_actives = [t for t in tontines_service.lister_tontines(db, id_client) if t.statut == "ACTIVE"]
    if tontines_actives:
        lignes.append("- Tontines actives :")
        for tontine in tontines_actives:
            tour_en_cours = next((t for t in tontine.tours if t.statut == "EN_COURS"), None)
            if tour_en_cours is None:
                lignes.append(f"  - {tontine.nom} : aucun tour en cours")
                continue
            nb_impayees = sum(1 for c in tour_en_cours.cotisations if not c.est_versee)
            retard = " — tour en retard" if tour_en_cours.date_prevue < date.today() and nb_impayees > 0 else ""
            lignes.append(
                f"  - {tontine.nom} : tour {tour_en_cours.numero}, {nb_impayees} cotisation(s) impayée(s){retard}"
            )

    lignes.extend(_construire_flux_et_projections(db, id_client, date.today()))
    return "\n".join(lignes)


def _construire_contexte_analyse(db: Session, id_client: int, type_analyse: Optional[str]) -> str:
    """
    Contexte enrichi injecté uniquement quand la question vient de l'onglet
    Analyse (voir poser_question) : l'historique détaillé des transactions
    (jamais seulement des agrégats — JARVIS doit pouvoir remettre en cause
    des dépenses précises, pas juste des totaux par catégorie), le score
    financier, et les résultats déjà calculés par le module Analyse pour le
    type que le client est en train de regarder — pour que JARVIS commente
    exactement ce que le client voit à l'écran, jamais un calcul divergent.

    Un type_analyse inconnu/absent ne fait jamais échouer la requête : on
    retombe simplement sur HABITUDES, jamais d'erreur remontée au client
    pour une valeur que lui-même n'a pas saisie (elle vient du frontend).
    """
    date_min = date.today() - timedelta(days=NB_JOURS_HISTORIQUE_TRANSACTIONS_ANALYSE)
    transactions = (
        db.query(Transaction)
        .filter(
            Transaction.id_client == id_client,
            Transaction.type.in_(("DEPENSE", "REVENU")),
            Transaction.date >= date_min,
        )
        .order_by(Transaction.date.desc())
        .limit(NB_TRANSACTIONS_MAX_CONTEXTE_ANALYSE)
        .all()
    )

    lignes = [
        f"- Historique des {len(transactions)} transactions les plus récentes "
        f"(sur les {NB_JOURS_HISTORIQUE_TRANSACTIONS_ANALYSE} derniers jours) :"
        if transactions
        else f"- Aucune transaction sur les {NB_JOURS_HISTORIQUE_TRANSACTIONS_ANALYSE} derniers jours."
    ]
    for transaction in transactions:
        categorie = transaction.categorie.nom if transaction.categorie else "—"
        signe = "+" if transaction.type == "REVENU" else "-"
        description = f" ({transaction.description})" if transaction.description else ""
        lignes.append(
            f"  - {transaction.date.isoformat()} : {signe}{transaction.montant} XAF, {categorie}{description}"
        )

    type_valide = type_analyse if type_analyse in analyse_service.CALCULATEURS_ANALYSE else "HABITUDES"
    resultat_analyse = analyse_service.obtenir_analyse_courante(db, id_client, type_valide)
    lignes.append(f"- Score financier du mois en cours : {resultat_analyse['score_financier']}/100")
    lignes.append(
        f"- Analyse {type_valide} du mois en cours (déjà affichée au client à l'écran) : "
        + json.dumps(resultat_analyse["resultats"], ensure_ascii=False, default=str)
    )

    if type_analyse in analyse_service.CALCULATEURS_PREDICTION:
        resultat_prediction = analyse_service.obtenir_prediction_courante(db, id_client, type_analyse)
        lignes.append(
            f"- Prédiction {type_analyse} déjà affichée au client à l'écran : "
            f"montant_predit={resultat_prediction['montant_predit']}, "
            f"recommandation=\"{resultat_prediction['recommandations']}\""
        )

    return "\n".join(lignes)


def _formatter_catalogue_pour_ia(comptes: list, categories: list) -> str:
    """
    Liste les comptes/catégories réels du client avec leur identifiant —
    seule source d'identifiants que JARVIS a le droit d'utiliser pour
    proposer une action (voir _valider_et_creer_actions, qui rejette tout
    id_compte/id_categorie ne figurant pas dans cette liste).
    """
    lignes = ["Comptes existants (id_compte : nom, type, solde) :"]
    if comptes:
        for compte in comptes:
            lignes.append(f"  - {compte.id_compte} : {compte.nom} ({compte.type}), {compte.solde} XAF")
    else:
        lignes.append("  - aucun compte pour l'instant")

    lignes.append("Catégories existantes (id_categorie : nom, type) :")
    categories_actives = [c for c in categories if c.est_actif]
    if categories_actives:
        for categorie in categories_actives:
            lignes.append(f"  - {categorie.id_categorie} : {categorie.nom} ({categorie.type})")
    else:
        lignes.append("  - aucune catégorie pour l'instant")

    return "\n".join(lignes)


def _valider_et_creer_actions(
    id_client: int, message: Message, actions_brutes: list, comptes: list, categories: list
) -> List[ActionIA]:
    """
    Convertit les actions proposées par le fournisseur IA en ActionIA
    EN_ATTENTE — ne les exécute jamais. Toute action référençant un
    id_compte/id_categorie halluciné (n'appartenant pas réellement au
    client) est silencieusement écartée : JARVIS ne peut pas se rattraper
    après coup sur un message déjà envoyé, mieux vaut ne rien proposer
    qu'une action incorrecte.
    """
    comptes_par_id = {compte.id_compte: compte for compte in comptes}
    categories_par_id = {c.id_categorie: c for c in categories if c.est_actif}
    date_expiration = maintenant_utc() + DUREE_VALIDITE_ACTION

    actions: List[ActionIA] = []
    for brute in actions_brutes:
        if not isinstance(brute, dict):
            continue
        type_action = brute.get("type")

        if type_action == "CREER_TRANSACTION":
            compte = comptes_par_id.get(brute.get("id_compte"))
            categorie = categories_par_id.get(brute.get("id_categorie"))
            type_transaction = brute.get("type_transaction")
            if compte is None or categorie is None or type_transaction not in TYPES_TRANSACTION_VALIDES:
                continue
            try:
                montant = Decimal(str(brute.get("montant")))
            except (InvalidOperation, TypeError):
                continue
            if montant <= 0:
                continue

            description = brute.get("description")
            libelle_type = "Dépense" if type_transaction == "DEPENSE" else "Revenu"
            resume = f"{libelle_type} de {montant} XAF ({categorie.nom}) sur {compte.nom}"
            donnees_cible = json.dumps({
                "id_compte": compte.id_compte,
                "id_categorie": categorie.id_categorie,
                "montant": str(montant),
                "type_transaction": type_transaction,
                "description": description,
            })
            actions.append(ActionIA(
                id_client=id_client, id_message=message.id_message, type_action="CREER_TRANSACTION",
                donnees_cible=donnees_cible, resume=resume, confirmation_token=secrets.token_urlsafe(24),
                statut="EN_ATTENTE", date_expiration=date_expiration,
            ))

        elif type_action == "CREER_COMPTE":
            nom = brute.get("nom")
            type_compte = brute.get("type_compte")
            if not nom or type_compte not in TYPES_COMPTE_VALIDES:
                continue
            try:
                solde_initial = Decimal(str(brute.get("solde_initial") or 0))
            except InvalidOperation:
                continue
            if solde_initial < 0:
                continue
            devise = brute.get("devise") or "XAF"

            resume = f"Nouveau compte « {nom} » ({type_compte})"
            if solde_initial > 0:
                resume += f" avec un dépôt initial de {solde_initial} {devise}"
            donnees_cible = json.dumps({
                "nom": nom, "type_compte": type_compte, "devise": devise, "solde_initial": str(solde_initial),
            })
            actions.append(ActionIA(
                id_client=id_client, id_message=message.id_message, type_action="CREER_COMPTE",
                donnees_cible=donnees_cible, resume=resume, confirmation_token=secrets.token_urlsafe(24),
                statut="EN_ATTENTE", date_expiration=date_expiration,
            ))

        elif type_action == "CREER_BUDGET":
            categorie = categories_par_id.get(brute.get("id_categorie"))
            if categorie is None or categorie.type != "DEPENSE":
                continue
            try:
                montant_limite = Decimal(str(brute.get("montant_limite")))
            except (InvalidOperation, TypeError):
                continue
            if montant_limite <= 0:
                continue

            # Toujours le mois en cours — jamais laissé au fournisseur IA de
            # choisir une période, un budget proposé porte forcément sur
            # "ce mois-ci" dans la conversation.
            aujourdhui = maintenant_utc()
            resume = f"Budget « {categorie.nom} » : {montant_limite} XAF pour {aujourdhui.strftime('%m/%Y')}"
            donnees_cible = json.dumps({
                "id_categorie": categorie.id_categorie,
                "montant_limite": str(montant_limite),
                "mois": aujourdhui.month,
                "annee": aujourdhui.year,
            })
            actions.append(ActionIA(
                id_client=id_client, id_message=message.id_message, type_action="CREER_BUDGET",
                donnees_cible=donnees_cible, resume=resume, confirmation_token=secrets.token_urlsafe(24),
                statut="EN_ATTENTE", date_expiration=date_expiration,
            ))

    return actions


def _construire_historique(conversation: Conversation) -> List[dict]:
    """Historique avant l'ajout de la nouvelle question (celle-ci est
    envoyée séparément par poser_question, jamais dupliquée ici)."""
    role_par_type = {"QUESTION": "user", "REPONSE": "assistant"}
    messages_precedents = conversation.messages[-NB_MESSAGES_CONTEXTE:]
    return [{"role": role_par_type[m.type], "content": m.contenu} for m in messages_precedents]


# Une question inhabituelle ou mal formulée ne doit jamais faire échouer
# tout l'échange à cause d'un simple aléa réseau/timeout ponctuel côté
# Groq — une seule tentative supplémentaire, jamais plus (pas de boucle
# qui retarderait indéfiniment une vraie panne du fournisseur).
NB_TENTATIVES_GROQ = 2


def _appeler_groq(system_prompt: str, historique: List[dict], question: str) -> dict:
    """
    Appel structuré (JSON mode) à l'API Groq, compatible OpenAI — pas de
    SDK dédié nécessaire, un simple appel HTTP suffit. Gemini reste
    configuré (settings.GEMINI_API_KEY) mais n'est pas utilisé ici, réservé
    à un usage futur (OCR, vocal...).
    """
    messages = [{"role": "system", "content": system_prompt}, *historique, {"role": "user", "content": question}]

    derniere_erreur: Optional[Exception] = None
    for tentative in range(1, NB_TENTATIVES_GROQ + 1):
        try:
            reponse = httpx.post(
                GROQ_API_URL,
                headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": GROQ_MODEL,
                    "messages": messages,
                    "response_format": {"type": "json_object"},
                    "temperature": 0.3,
                },
                timeout=20.0,
            )
            reponse.raise_for_status()
            contenu_brut = reponse.json()["choices"][0]["message"]["content"]
            return json.loads(contenu_brut)
        except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError) as erreur:
            derniere_erreur = erreur
            corps_reponse = getattr(erreur, "response", None)
            logger.warning(
                "Échec Groq (chat completions), tentative %d/%d : type=%s message=%s statut=%s corps=%s",
                tentative, NB_TENTATIVES_GROQ, type(erreur).__name__, erreur,
                getattr(corps_reponse, "status_code", None), getattr(corps_reponse, "text", "")[:500],
            )
            if tentative < NB_TENTATIVES_GROQ:
                time.sleep(0.5)

    # Toujours logué côté serveur : le message générique renvoyé au client
    # (voir router.poser_question) ne dit jamais pourquoi — sans ce log,
    # une clé invalide ou un modèle retiré du catalogue Groq (déjà arrivé,
    # voir GROQ_MODEL) serait indiagnosticable à distance.
    raise ServiceIAIndisponibleError(str(derniere_erreur))


def poser_question(
    db: Session, id_client: int, id_conversation: UUID, contenu: str, canal: str = "TEXTE",
    type_analyse: Optional[str] = None,
) -> Message:
    conversation = obtenir_conversation_du_client(db, id_conversation, id_client)
    if conversation is None:
        raise ConversationIntrouvableError()

    historique = _construire_historique(conversation)

    question = Message(id_conversation=conversation.id_conversation, contenu=contenu, type="QUESTION", canal=canal)
    db.add(question)

    contexte_financier = _construire_contexte_financier(db, id_client)
    # Uniquement construit quand la question vient de l'onglet Analyse (voir
    # AnalyseSection côté frontend) — jamais pour la bulle de chat générale,
    # pour ne pas alourdir un simple "quel est mon solde ?" avec tout
    # l'historique de transactions et les calculs du module Analyse.
    contexte_analyse = (
        "\nContexte d'analyse actuel (le client te consulte depuis l'onglet Analyse) :\n"
        + _construire_contexte_analyse(db, id_client, type_analyse)
        if type_analyse
        else ""
    )
    comptes = comptes_service.lister_comptes(db, id_client)
    categories = budgets_service.obtenir_categories(db, id_client)
    catalogue = _formatter_catalogue_pour_ia(comptes, categories)
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        contexte_financier=contexte_financier,
        contexte_analyse_supplementaire=contexte_analyse,
        catalogue_comptes_categories=catalogue,
    )

    try:
        donnees = _appeler_groq(system_prompt, historique, contenu)
    except ServiceIAIndisponibleError:
        # La question reste enregistrée même si JARVIS n'a pas pu répondre
        # — rien n'est perdu, le client peut réessayer.
        db.commit()
        raise

    montant_brut = donnees.get("montant_suggere")

    reponse = Message(
        id_conversation=conversation.id_conversation,
        contenu=donnees.get("contenu") or "",
        type="REPONSE",
        canal=canal,
        necessite_clarification=bool(donnees.get("necessite_clarification", False)),
        options_suggerees=donnees.get("options_suggerees"),
        peut_se_permettre=donnees.get("peut_se_permettre"),
        montant_suggere=Decimal(str(montant_brut)) if montant_brut is not None else None,
        conseil_supplementaire=donnees.get("conseil_supplementaire"),
    )
    db.add(reponse)
    db.flush()  # pour obtenir id_message avant de créer les ActionIA liées

    actions_proposees = _valider_et_creer_actions(
        id_client, reponse, donnees.get("actions") or [], comptes, categories
    )
    db.add_all(actions_proposees)

    conversation.date_dernier_message = maintenant_utc()
    if conversation.titre is None:
        conversation.titre = contenu[:100]

    db.commit()
    db.refresh(reponse)
    return reponse


def _pcm_vers_wav(pcm: bytes, sample_rate: int = GEMINI_TTS_SAMPLE_RATE) -> bytes:
    """Gemini renvoie du PCM brut (mono, 16 bits) sans en-tête — on
    l'enveloppe dans un conteneur WAV standard pour qu'il soit lisible par
    n'importe quel lecteur audio côté client."""
    tampon = io.BytesIO()
    with wave.open(tampon, "wb") as fichier_wav:
        fichier_wav.setnchannels(1)
        fichier_wav.setsampwidth(2)
        fichier_wav.setframerate(sample_rate)
        fichier_wav.writeframes(pcm)
    return tampon.getvalue()


def _transcrire_audio(contenu_audio: bytes, nom_fichier: str, type_contenu: str) -> str:
    """Voix du client -> texte, via Whisper hébergé sur Groq (même clé que
    le chat)."""
    try:
        reponse = httpx.post(
            GROQ_TRANSCRIPTION_URL,
            headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
            files={"file": (nom_fichier, contenu_audio, type_contenu)},
            data={"model": GROQ_WHISPER_MODEL, "language": "fr"},
            timeout=30.0,
        )
        reponse.raise_for_status()
        texte = reponse.json()["text"]
    except (httpx.HTTPError, KeyError) as erreur:
        corps_reponse = getattr(erreur, "response", None)
        logger.warning(
            "Échec Groq (transcription) : type=%s message=%s statut=%s corps=%s",
            type(erreur).__name__, erreur, getattr(corps_reponse, "status_code", None),
            getattr(corps_reponse, "text", "")[:500],
        )
        raise ServiceIAIndisponibleError(str(erreur))

    if not texte or not texte.strip():
        raise ServiceIAIndisponibleError("Transcription vide.")
    return texte.strip()


def _synthetiser_voix(texte: str) -> bytes:
    """Réponse texte de JARVIS -> voix, via Gemini (réservé à cet usage,
    jamais utilisé pour le raisonnement financier lui-même)."""
    try:
        reponse = httpx.post(
            GEMINI_TTS_URL,
            params={"key": settings.GEMINI_API_KEY},
            json={
                "contents": [{"parts": [{"text": texte}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": GEMINI_TTS_VOICE}}
                    },
                },
            },
            # 30s s'est déjà avéré trop court pour une réponse un peu longue
            # (ex. l'explication d'un plan budgétaire complet) — un
            # ReadTimeout dégradait alors silencieusement vers du texte
            # seul (voir le catch ci-dessous) alors que la synthèse aurait
            # simplement fini par aboutir.
            timeout=60.0,
        )
        reponse.raise_for_status()
        donnees = reponse.json()
        audio_base64 = donnees["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
        pcm = base64.b64decode(audio_base64)
    except (httpx.HTTPError, KeyError, IndexError) as erreur:
        corps_reponse = getattr(erreur, "response", None)
        logger.warning(
            "Échec Gemini (synthèse vocale) : type=%s message=%s statut=%s corps=%s",
            type(erreur).__name__, erreur, getattr(corps_reponse, "status_code", None),
            getattr(corps_reponse, "text", "")[:500],
        )
        raise ServiceIAIndisponibleError(str(erreur))

    return _pcm_vers_wav(pcm)


def poser_question_vocale(
    db: Session, id_client: int, id_conversation: UUID, contenu_audio: bytes, nom_fichier: str, type_contenu: str
) -> Tuple[Message, Optional[bytes]]:
    """
    Voix -> texte -> même raisonnement financier que le chat écrit (aucune
    logique dupliquée) -> texte -> voix. Si la transcription échoue, rien
    n'est créé (on n'a même pas de question exploitable). Si seule la
    synthèse vocale finale échoue, la réponse texte reste renvoyée avec
    audio=None plutôt que de perdre un raisonnement déjà réussi et
    persisté — mieux vaut une réponse affichée sans voix qu'aucune réponse.
    """
    texte_transcrit = _transcrire_audio(contenu_audio, nom_fichier, type_contenu)
    message = poser_question(db, id_client, id_conversation, texte_transcrit, canal="VOCAL")

    try:
        audio_reponse = _synthetiser_voix(message.contenu)
    except ServiceIAIndisponibleError:
        return message, None

    return message, audio_reponse


# --- Confirmation des actions proposées par JARVIS ---

def _obtenir_action_en_attente(db: Session, id_client: int, id_action: UUID) -> ActionIA:
    action = (
        db.query(ActionIA)
        .filter(ActionIA.id_action == id_action, ActionIA.id_client == id_client)
        .first()
    )
    if action is None or action.statut != "EN_ATTENTE":
        raise ActionIntrouvableError()
    return action


def confirmer_action(db: Session, id_client: int, id_action: UUID) -> ActionIA:
    """
    Exécute réellement l'action proposée par JARVIS, en passant
    systématiquement par les vraies fonctions de service des modules
    cibles (jamais de logique dupliquée) — tous les garde-fous existants
    s'appliquent donc automatiquement (solde jamais négatif, détection de
    transaction suspecte...). Si le compte/la catégorie a été désactivé ou
    le solde est devenu insuffisant depuis la proposition, l'exception du
    module cible remonte telle quelle et l'action reste EN_ATTENTE — le
    client peut réessayer plus tard, jusqu'à expiration.
    """
    action = _obtenir_action_en_attente(db, id_client, id_action)

    if action.date_expiration is not None and maintenant_utc() > action.date_expiration:
        action.statut = "ANNULE"
        db.commit()
        raise ActionExpireeError()

    donnees = json.loads(action.donnees_cible)

    if action.type_action == "CREER_TRANSACTION":
        transactions_service.enregistrer_transaction(
            db, id_client,
            TransactionCreate(
                id_compte=donnees["id_compte"],
                id_categorie=donnees["id_categorie"],
                montant=Decimal(donnees["montant"]),
                type=donnees["type_transaction"],
                description=donnees.get("description"),
            ),
        )
    elif action.type_action == "CREER_COMPTE":
        comptes_service.creer_compte(
            db, id_client,
            CompteFinancierCreate(
                nom=donnees["nom"],
                type=donnees["type_compte"],
                devise=donnees.get("devise", "XAF"),
                solde_initial=Decimal(donnees["solde_initial"]),
            ),
        )
    elif action.type_action == "CREER_BUDGET":
        budgets_service.creer_budget(
            db, id_client,
            BudgetCreate(
                id_categorie=donnees["id_categorie"],
                montant_limite=Decimal(donnees["montant_limite"]),
                mois=donnees["mois"],
                annee=donnees["annee"],
            ),
        )

    action.statut = "EXECUTE"
    db.commit()
    db.refresh(action)
    return action


def annuler_action(db: Session, id_client: int, id_action: UUID) -> ActionIA:
    action = _obtenir_action_en_attente(db, id_client, id_action)
    action.statut = "ANNULE"
    db.commit()
    db.refresh(action)
    return action
