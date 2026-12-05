"""
Contenu de l'e-mail de relance d'inactivité, selon le profil d'usage du
client. La mise en page (logo, carte, pied de page) est commune à tous les
e-mails MyNkap : voir app.core.emails.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from app.core.config import settings
from app.core.emails import POLICE, TEXTE, TEXTE_DOUX, VERT, VERT_CLAIR, bouton, e, encadre, entete, mise_en_page, section


@dataclass
class ContenuRelance:
    sujet: str
    preheader: str
    badge: str
    titre: str
    paragraphe: str
    infos: list[tuple[str, str]]
    astuce: str
    bouton_appli: str
    # Texte court de la notification (push et dans l'application).
    message_court: str = ""


def _date(valeur: Optional[datetime]) -> str:
    return valeur.strftime("%d/%m/%Y") if valeur else "—"


def contenu_pour(profil: str, numero: int, prenom: str, nb_operations: int,
                 date_inscription: Optional[datetime], derniere_activite: Optional[datetime]) -> ContenuRelance:
    dernier = numero == 2
    if profil == "JAMAIS_COMMENCE":
        return ContenuRelance(
            sujet="Qu'est-ce qui vous a freiné ?" if dernier else "On vous aide à démarrer sur MyNkap ?",
            preheader="Une minute pour nous dire ce qui vous a freiné, sans vous connecter.",
            badge="Dernier message" if dernier else "Vos premiers pas",
            titre=f"{prenom}, on vous aide à démarrer ?",
            paragraphe=(
                "Vous avez créé votre compte MyNkap, mais vous n'avez encore enregistré aucune opération. "
                "Nous aimerions comprendre ce qui vous a freiné, pour rendre les premiers pas plus simples."
            ),
            infos=[("Compte créé le", _date(date_inscription)), ("Opérations enregistrées", "0")],
            astuce="Commencez par noter votre dernière dépense : cela prend 10 secondes, "
                   "et MyNkap fait les calculs pour vous.",
            bouton_appli="Enregistrer ma première dépense",
            message_court="Qu'est-ce qui vous a freiné ? Dites-le-nous en une minute, quelques cases à cocher.",
        )
    if profil == "ARRETE_TOT":
        return ContenuRelance(
            sujet="Pourquoi avoir arrêté ?" if dernier else "Vous aviez bien commencé sur MyNkap",
            preheader="Dites-nous ce qui n'a pas marché pour vous, en une minute.",
            badge="Dernier message" if dernier else "Votre avis compte",
            titre=f"{prenom}, vous aviez bien commencé",
            paragraphe=(
                f"Vous aviez enregistré {nb_operations} opération{'s' if nb_operations > 1 else ''}, "
                "puis vous vous êtes arrêté(e). Nous voulons comprendre ce qui n'a pas marché pour vous."
            ),
            infos=[
                ("Opérations enregistrées", str(nb_operations)),
                ("Dernière saisie", _date(derniere_activite)),
            ],
            astuce="Les transactions récurrentes et les modèles enregistrent pour vous ce qui revient "
                   "chaque mois : loyer, salaire, forfait…",
            bouton_appli="Reprendre où j'en étais",
            message_court="Vous aviez bien commencé : dites-nous ce qui n'a pas marché, en une minute.",
        )
    return ContenuRelance(
        sujet="Qu'est-ce qui vous ferait revenir ?" if dernier else "Pourquoi avez-vous arrêté MyNkap ?",
        preheader="Votre expérience nous intéresse : qu'est-ce qui vous a fait arrêter ?",
        badge="Dernier message" if dernier else "Votre avis",
        titre=f"{prenom}, qu'est-ce qui vous a fait arrêter ?",
        paragraphe=(
            f"Vous avez suivi vos finances sur MyNkap avec {nb_operations} opérations enregistrées, "
            "puis vous n'avez plus rien enregistré. Votre expérience nous intéresse : qu'est-ce qui vous a fait arrêter ?"
        ),
        infos=[
            ("Opérations enregistrées", str(nb_operations)),
            ("Dernière saisie", _date(derniere_activite)),
        ],
        astuce="Vos comptes, budgets et objectifs sont toujours là, exactement comme vous les avez laissés.",
        bouton_appli="Retrouver mon tableau de bord",
        message_court="Qu'est-ce qui vous a fait arrêter ? Votre avis nous aide à améliorer MyNkap.",
    )


def construire_html(contenu: ContenuRelance, numero: int, token: str) -> str:
    base = settings.FRONTEND_URL.rstrip("/")
    lien_questionnaire = f"{base}/retour?token={token}"
    lien_appli = f"{base}/login"
    lien_stop = f"{base}/retour?token={token}&stop=1"

    infos = "".join(
        f'<td width="50%" valign="top" style="padding:14px 16px;font-family:{POLICE};">'
        f'<div style="font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:{TEXTE_DOUX};">{e(libelle)}</div>'
        f'<div style="font-size:20px;font-weight:800;color:{VERT};margin-top:4px;">{e(valeur)}</div></td>'
        for libelle, valeur in contenu.infos
    )
    mot_fin = (
        f'<p style="margin:18px 0 0;font-size:13px;color:{TEXTE_DOUX};text-align:center;">'
        "C'est notre dernier message à ce sujet. Merci d'avoir essayé MyNkap.</p>"
        if numero == 2 else ""
    )
    sections = (
        entete(contenu.badge, contenu.titre, e(contenu.paragraphe))
        + section(
            f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" bgcolor="{VERT_CLAIR}" '
            f'style="background-color:{VERT_CLAIR};border-radius:12px;"><tr>{infos}</tr></table>',
            haut=22,
            bas=4,
        )
        + section(
            f'<p style="margin:0 0 6px;font-size:17px;font-weight:800;color:{TEXTE};">Une minute pour nous aider ?</p>'
            f'<p style="margin:0 0 22px;font-size:14px;line-height:1.6;color:{TEXTE_DOUX};">Quelques cases à cocher, '
            "sans vous connecter. Chaque réponse est lue par l'équipe.</p>"
            + bouton(lien_questionnaire, "Répondre au questionnaire")
            + f'<p style="margin:18px 0 0;font-size:14px;"><a href="{lien_appli}" target="_blank" '
            f'style="color:{VERT};font-weight:700;text-decoration:underline;">{e(contenu.bouton_appli)} &rarr;</a></p>',
            haut=28,
            bas=6,
            centre=True,
        )
        + section(encadre(f"<strong>Le saviez-vous ?</strong> {e(contenu.astuce)}") + mot_fin, haut=26, bas=34)
    )
    pied = (
        "Vous recevez cet e-mail car vous avez un compte MyNkap.<br>"
        f'<a href="{lien_stop}" target="_blank" style="color:{TEXTE_DOUX};text-decoration:underline;">'
        "Ne plus recevoir ces e-mails</a>"
    )
    return mise_en_page(contenu.sujet, contenu.preheader, sections, pied)
