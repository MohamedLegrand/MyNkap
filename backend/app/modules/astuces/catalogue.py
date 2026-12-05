"""
Catalogue des astuces « Le saviez-vous ? » sur les fonctionnalités de
MyNkap, envoyées une par semaine à chaque client (voir astuces.service).

`lien` : chemin interne de l'application mobile (le web le traduit en
onglet du tableau de bord, voir NotificationsPanel). `deja_utilise` : le
client se sert déjà de la fonctionnalité → l'astuce est sautée pour lui.
`acces` : droit du plan nécessaire (attribut de Plan) — si le plan du
client ne l'inclut pas, le message le précise.
"""
from dataclasses import dataclass
from typing import Callable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class Astuce:
    code: str
    titre: str
    message: str
    lien: str
    deja_utilise: Optional[Callable[[Session, int], bool]] = None
    acces: Optional[str] = None


def _existe(modele_chemin: str, minimum: int = 1, **filtres) -> Callable[[Session, int], bool]:
    def verifier(db: Session, id_client: int) -> bool:
        module, classe = modele_chemin.rsplit(".", 1)
        modele = getattr(__import__(module, fromlist=[classe]), classe)
        requete = db.query(func.count()).select_from(modele).filter(modele.id_client == id_client)
        for champ, valeur in filtres.items():
            requete = requete.filter(getattr(modele, champ) == valeur)
        return (requete.scalar() or 0) >= minimum
    return verifier


ASTUCES: tuple[Astuce, ...] = (
    Astuce(
        "VOCAL_JARVIS",
        "Le saviez-vous ? Dictez vos dépenses à JARVIS",
        "Dites simplement « J'ai payé 2 000 F de taxi » à JARVIS : la dépense est enregistrée, sans rien taper.",
        "/jarvis",
        _existe("app.modules.jarvis.models.Conversation"),
        "acces_jarvis",
    ),
    Astuce(
        "RECURRENCES",
        "Le saviez-vous ? Saisissez-le une seule fois",
        "Loyer, salaire, forfait internet : créez une transaction récurrente et MyNkap l'enregistre "
        "automatiquement chaque mois.",
        "/recurrences",
        _existe("app.modules.transactions.models.TransactionRecurrente"),
        "acces_recurrentes",
    ),
    Astuce(
        "BUDGETS",
        "Le saviez-vous ? Une alerte avant de dépasser",
        "Fixez un budget par catégorie (nourriture, transport…) : MyNkap vous alerte à 80 % puis à 100 %.",
        "/budgets",
        _existe("app.modules.budgets.models.Budget"),
    ),
    Astuce(
        "EPARGNE",
        "Le saviez-vous ? Épargnez pour un projet",
        "Créez un objectif d'épargne (moto, rentrée scolaire, voyage…) et suivez votre progression mois après mois.",
        "/epargne",
        _existe("app.modules.epargne.models.ObjectifEpargne"),
        "acces_epargne",
    ),
    Astuce(
        "COMPTES_MULTIPLES",
        "Le saviez-vous ? Tous vos comptes au même endroit",
        "Orange Money, MTN MoMo, banque, espèces : ajoutez chaque compte et voyez votre patrimoine total d'un coup d'œil.",
        "/comptes",
        _existe("app.modules.comptes.models.CompteFinancier", minimum=3),
    ),
    Astuce(
        "TRANSFERTS",
        "Le saviez-vous ? Déplacez votre argent entre comptes",
        "Un retrait Mobile Money vers vos espèces ? Faites un virement entre vos comptes : vos soldes restent justes.",
        "/transferts",
        _existe("app.modules.transactions.models.Transfert"),
    ),
    Astuce(
        "MODELES",
        "Le saviez-vous ? Vos dépenses habituelles en un geste",
        "Enregistrez un modèle (taxi du matin, recharge de crédit…) et rejouez-le en un seul appui.",
        "/modeles",
        _existe("app.modules.transactions.models.TemplateTransaction"),
        "acces_templates",
    ),
    Astuce(
        "DETTES",
        "Le saviez-vous ? N'oubliez plus qui vous doit",
        "Notez l'argent prêté ou emprunté : MyNkap suit les remboursements pour vous.",
        "/dettes",
        _existe("app.modules.dettes.models.Dette"),
        "acces_dettes",
    ),
    Astuce(
        "SIMULATEUR",
        "Le saviez-vous ? Combien mettre de côté chaque mois ?",
        "Le simulateur d'épargne calcule l'effort mensuel pour atteindre votre objectif à la date voulue.",
        "/epargne/simulateur",
    ),
    Astuce(
        "ANALYSE",
        "Le saviez-vous ? MyNkap anticipe vos fins de mois",
        "L'analyse financière repère vos plus grosses dépenses et prévoit vos soldes des prochaines semaines.",
        "/analyse",
        None,
        "acces_analyse",
    ),
    Astuce(
        "RAPPORTS",
        "Le saviez-vous ? Votre bilan en PDF",
        "Générez un rapport de vos finances sur la période de votre choix, prêt à imprimer ou à partager.",
        "/rapports",
        _existe("app.modules.rapports.models.Rapport"),
        "acces_rapport",
    ),
)
