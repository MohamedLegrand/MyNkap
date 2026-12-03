"""
Numéros de téléphone des clients : un seul format en base, international
sans espaces (ex. « +237655500393 »).

Le client choisit son pays (indicatif, +237 par défaut) AVANT de saisir
son numéro (voir le sélecteur du web et du mobile) ; le backend vérifie
ensuite que le numéro est plausible pour ce pays. Pays = ceux couverts par
le paiement Mobile Money (même liste que frontend/src/utils/telephone.ts
et mynkap-mobile/lib/core/utils/telephone.dart).
"""
import re
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class PaysTelephone:
    code: str
    nom: str
    indicatif: str
    longueur_min: int
    longueur_max: int
    # Le 0 initial fait partie du numéro (Côte d'Ivoire, Bénin depuis le
    # passage à 10 chiffres) ; ailleurs c'est un préfixe local à retirer.
    garder_zero: bool = False
    premiers_chiffres: Optional[str] = None


PAYS = (
    PaysTelephone("CM", "Cameroun", "237", 9, 9, premiers_chiffres="26"),
    PaysTelephone("SN", "Sénégal", "221", 9, 9),
    PaysTelephone("CI", "Côte d'Ivoire", "225", 10, 10, garder_zero=True),
    PaysTelephone("GA", "Gabon", "241", 7, 9),
    PaysTelephone("CD", "RD Congo", "243", 9, 9),
    PaysTelephone("CG", "Congo", "242", 9, 9),
    PaysTelephone("TD", "Tchad", "235", 8, 8),
    PaysTelephone("CF", "Centrafrique", "236", 8, 8),
    PaysTelephone("ML", "Mali", "223", 8, 8),
    PaysTelephone("BF", "Burkina Faso", "226", 8, 8),
    PaysTelephone("TG", "Togo", "228", 8, 8),
    PaysTelephone("BJ", "Bénin", "229", 8, 10, garder_zero=True),
    PaysTelephone("NE", "Niger", "227", 8, 8),
    PaysTelephone("GW", "Guinée-Bissau", "245", 7, 9),
    PaysTelephone("GN", "Guinée", "224", 9, 9),
    PaysTelephone("GM", "Gambie", "220", 7, 7),
)
_PAR_INDICATIF = {p.indicatif: p for p in PAYS}

_SEPARATEURS = re.compile(r"[\s\-.=()/]")

MESSAGE_FORMAT = "Choisissez votre pays puis saisissez votre numéro de téléphone."


def _pays_pour(chiffres: str) -> Optional[PaysTelephone]:
    # Tous les indicatifs pris en charge font 3 chiffres.
    return _PAR_INDICATIF.get(chiffres[:3])


def _verifier_national(pays: PaysTelephone, national: str) -> str:
    if not pays.garder_zero:
        national = national.lstrip("0")
    if not pays.longueur_min <= len(national) <= pays.longueur_max:
        if pays.longueur_min == pays.longueur_max:
            attendu = f"{pays.longueur_min} chiffres"
        else:
            attendu = f"{pays.longueur_min} à {pays.longueur_max} chiffres"
        raise ValueError(f"Un numéro {pays.nom} ({'+' + pays.indicatif}) compte {attendu} après l'indicatif.")
    if pays.premiers_chiffres and national[0] not in pays.premiers_chiffres:
        raise ValueError(f"Ce numéro ne correspond pas à un numéro {pays.nom} valide.")
    return national


def normaliser_telephone(valeur: str) -> str:
    """
    Retourne le numéro au format « +<indicatif><numéro> », ou lève
    ValueError avec un message affichable.

    Accepte aussi, pour les anciennes versions de l'application (sans
    sélecteur de pays), un numéro camerounais sans indicatif.
    """
    brut = _SEPARATEURS.sub("", (valeur or "").strip())
    if brut.startswith("00"):
        brut = "+" + brut[2:]

    if brut.startswith("+"):
        chiffres = brut[1:]
        if not chiffres.isdigit():
            raise ValueError(MESSAGE_FORMAT)
        pays = _pays_pour(chiffres)
        if pays is None:
            raise ValueError("Ce pays n'est pas encore pris en charge par MyNkap.")
        return f"+{pays.indicatif}{_verifier_national(pays, chiffres[3:])}"

    if not brut.isdigit():
        raise ValueError(MESSAGE_FORMAT)
    cameroun = _PAR_INDICATIF["237"]
    if brut.startswith("237") and len(brut) == 12:
        return f"+237{_verifier_national(cameroun, brut[3:])}"
    if len(brut.lstrip("0")) == 9:
        return f"+237{_verifier_national(cameroun, brut)}"
    raise ValueError(MESSAGE_FORMAT)


def telephone_valide(valeur: Optional[str]) -> bool:
    """Le numéro enregistré est-il déjà au bon format ? (signalement admin)"""
    if not valeur:
        return False
    try:
        return normaliser_telephone(valeur) == valeur
    except ValueError:
        return False
