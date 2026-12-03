from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

# Profils d'usage — un client qui n'a jamais commencé ne s'arrête pas pour
# les mêmes raisons qu'un client qui a suivi ses finances pendant des mois.
# Voir relances.service.determiner_profil.
PROFILS = ("JAMAIS_COMMENCE", "ARRETE_TOT", "ARRETE_APRES_USAGE")

# Raisons proposées selon le profil (cases à cocher). La raison liée au prix
# est ajoutée selon le plan (voir relances.service.raisons_pour). Le libellé
# affiché vit côté frontend (traductions) ; le backend ne stocke que le code.
RAISONS_PAR_PROFIL = {
    "JAMAIS_COMMENCE": (
        "PAS_SU_COMMENCER",        # je ne savais pas par où commencer
        "PAS_LE_TEMPS",
        "CONFIANCE",               # j'hésite à y mettre mes informations
        "JUSTE_CURIEUX",           # je voulais juste découvrir
        "PAS_CE_QUE_J_ATTENDAIS",
        "PROBLEME_TECHNIQUE",
    ),
    "ARRETE_TOT": (
        "TROP_DE_SAISIE",          # noter chaque dépense prend trop de temps
        "OUBLI",                   # j'oublie de noter mes dépenses
        "PAS_UTILE",               # je ne vois pas ce que ça m'apporte
        "FONCTIONS_PAS_CLAIRES",
        "AUTRE_SOLUTION",
        "PROBLEME_TECHNIQUE",
    ),
    "ARRETE_APRES_USAGE": (
        "PAUSE",                   # simple pause, je vais revenir
        "BESOIN_COUVERT",          # objectif atteint / plus besoin
        "TROP_DE_SAISIE",
        "FONCTIONNALITE_MANQUANTE",
        "AUTRE_SOLUTION",
        "PROBLEME_TECHNIQUE",
    ),
}
RAISON_PRIX_GRATUIT = "FONCTIONS_PAYANTES"   # ce qui m'intéresse est payant
RAISON_PRIX_PAYANT = "ABONNEMENT_TROP_CHER"  # trop cher pour ce que j'en fais
RAISON_AUTRE = "AUTRE"

TOUTES_LES_RAISONS = tuple(dict.fromkeys(
    [code for codes in RAISONS_PAR_PROFIL.values() for code in codes]
    + [RAISON_PRIX_GRATUIT, RAISON_PRIX_PAYANT, RAISON_AUTRE]
))
CodeRaison = Literal[TOUTES_LES_RAISONS]  # type: ignore[valid-type]


class JetonRelanceRequest(BaseModel):
    # Dans le corps, jamais dans l'URL de l'API : un jeton dans un chemin
    # finit dans les journaux d'accès du serveur.
    token: str = Field(..., min_length=10, max_length=64)


class QuestionnaireOut(BaseModel):
    """Ce qu'il faut pour personnaliser la page du questionnaire."""
    prenom: str
    profil: str
    raisons: List[str]
    nb_operations: int
    date_inscription: datetime
    derniere_activite: Optional[datetime]
    deja_repondu: bool
    relances_desactivees: bool


class ReponseQuestionnaireRequest(JetonRelanceRequest):
    canal: Literal["web", "mobile"] = "web"
    raisons: List[CodeRaison] = Field(..., min_length=1, max_length=len(TOUTES_LES_RAISONS))
    commentaire: Optional[str] = Field(None, max_length=1000)

    @field_validator("raisons")
    @classmethod
    def _sans_doublon(cls, valeur: List[str]) -> List[str]:
        return list(dict.fromkeys(valeur))

    @field_validator("commentaire")
    @classmethod
    def _commentaire_texte_brut(cls, valeur: Optional[str]) -> Optional[str]:
        if valeur is None:
            return None
        valeur = valeur.strip()
        if "<" in valeur or ">" in valeur:
            raise ValueError("Le commentaire ne peut pas contenir de balises HTML.")
        return valeur or None


# --- Administration ---

class RaisonCompteOut(BaseModel):
    raison: str
    nombre: int


class StatsProfilOut(BaseModel):
    profil: str
    relances_envoyees: int
    reponses: int
    par_raison: List[RaisonCompteOut]


class StatsRetoursOut(BaseModel):
    relances_envoyees: int
    clients_relances: int
    reponses: int
    # Clients revenus sur MyNkap après au moins une relance.
    clients_revenus: int
    desinscriptions: int
    par_profil: List[StatsProfilOut]


class RetourInactiviteItem(BaseModel):
    id_relance: int
    id_client: int
    nom_client: str
    email_client: str
    numero: int
    profil: str
    canaux: List[str]
    canal_reponse: Optional[str]
    raisons: List[str]
    commentaire: Optional[str]
    date_envoi: datetime
    date_reponse: datetime
    revenu: bool


class RetoursInactiviteResponse(BaseModel):
    stats: StatsRetoursOut
    total: int
    page: int
    page_size: int
    items: List[RetourInactiviteItem]
