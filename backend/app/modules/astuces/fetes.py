"""
Messages de fête : Noël (25 décembre) et Nouvel An (1er janvier).

E-mail illustré et notification dans l'application, envoyés une fois par
an à chaque client actif qui n'a pas coupé les astuces et encouragements
(même interrupteur, Paramètres). L'envoi est tracé dans astuces_envoyees
avec le code NOEL-<année> / NOUVEL-AN-<année> : jamais deux fois le même
message au même client, même si la tâche est relancée.
"""
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo
from decimal import Decimal
from typing import Callable, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.emails import POLICE, TEXTE, TEXTE_DOUX, VERT, bouton, e, mise_en_page, section
from app.core.time import maintenant_utc
from app.modules.analyse import service as analyse_service
from app.modules.astuces.models import AstuceEnvoyee
from app.modules.auth.models import Client
from app.modules.notifications import service as notifications_service
from app.modules.transactions.models import Transaction, Transfert

TYPE_NOTIFICATION = "FETE"
ROUGE_NOEL = "#8E1F2F"
OR = "#D4AF37"
OR_CLAIR = "#F6EBC8"
VERT_NUIT = "#163A1C"


@dataclass
class MessageFete:
    code: str
    sujet: str
    html: str
    titre_notification: str
    message_notification: str
    lien: str


def _montant(valeur: Decimal) -> str:
    return f"{int(valeur):,}".replace(",", " ") + " FCFA"


def _base() -> str:
    return settings.FRONTEND_URL.rstrip("/")


def _url_image(nom: str) -> str:
    """Images hébergées par le site public (frontend/public/emails), comme
    le logo : une messagerie ne charge que des adresses publiques."""
    return f"{settings.EMAIL_LOGO_URL.rsplit('/', 1)[0]}/emails/{nom}"


# L'image du Nouvel An porte l'année écrite dessus : elle n'est utilisée que
# cette année-là (ajouter nouvel-an.jpg de l'année suivante le moment venu).
ANNEE_IMAGE_NOUVEL_AN = 2027


def _image(url: str, alt: str) -> str:
    return (
        f'<tr><td style="padding:0;line-height:0;font-size:0;">'
        f'<img src="{url}" width="600" alt="{e(alt)}" '
        'style="display:block;width:100%;max-width:600px;height:auto;border:0;"></td></tr>'
    )


def _bandeau(fond: str, surtitre: str, titre: str, sous_titre: str, couleur_titre: str, decor: str) -> str:
    """Bandeau de fête en haut de la carte : tableaux et styles en ligne
    seulement, aucune image (rendu identique dans Gmail et Outlook)."""
    return (
        f'<tr><td bgcolor="{fond}" style="background-color:{fond};padding:24px 24px 22px;text-align:center;'
        f'font-family:{POLICE};">'
        f'<div style="font-size:13px;letter-spacing:.22em;text-transform:uppercase;color:{OR_CLAIR};">'
        f"{e(surtitre)}</div>"
        f'<div style="margin-top:6px;font-size:36px;line-height:1.15;font-weight:800;color:{couleur_titre};">{e(titre)}</div>'
        f'<div style="margin-top:10px;font-size:15px;color:#FFFFFF;opacity:.9;">{e(sous_titre)}</div>'
        f'<div style="margin-top:12px;font-size:16px;letter-spacing:10px;color:{OR};">{decor}</div>'
        "</td></tr>"
    )


def _paragraphe(texte_html: str, haut: int = 0) -> str:
    return f'<p style="margin:{haut}px 0 0;font-size:16px;line-height:1.7;color:{TEXTE};">{texte_html}</p>'


def _chiffre(libelle: str, valeur: str, couleur: str) -> str:
    return (
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" '
        f'style="background-color:#FBF8EC;border:1px solid {OR_CLAIR};border-radius:12px;">'
        f'<tr><td style="padding:16px 18px;font-family:{POLICE};text-align:center;">'
        f'<div style="font-size:13px;color:{TEXTE_DOUX};">{e(libelle)}</div>'
        f'<div style="margin-top:4px;font-size:24px;font-weight:800;color:{couleur};">{e(valeur)}</div>'
        "</td></tr></table>"
    )


def _liste_numerotee(elements: list[str], couleur: str) -> str:
    lignes = "".join(
        '<tr>'
        f'<td width="34" valign="top" style="padding:0 0 16px;">'
        f'<div style="width:26px;height:26px;line-height:26px;border-radius:13px;background-color:{couleur};'
        f'color:#FFFFFF;font-size:13px;font-weight:700;text-align:center;font-family:{POLICE};">{i}</div></td>'
        f'<td valign="top" style="padding:2px 0 16px;font-family:{POLICE};font-size:15px;line-height:1.6;color:{TEXTE};">'
        f"{contenu}</td></tr>"
        for i, contenu in enumerate(elements, start=1)
    )
    return f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">{lignes}</table>'


def _signature() -> str:
    return (
        f'<p style="margin:0;font-size:15px;line-height:1.6;color:{TEXTE};">Joyeuses fêtes,<br>'
        f'<strong style="color:{VERT};">L\'équipe MyNkap</strong></p>'
    )


def _pied() -> str:
    return (
        "Vous recevez cet e-mail car les astuces et encouragements sont activés sur votre compte MyNkap.<br>"
        f'<a href="{_base()}/dashboard?tab=settings" target="_blank" style="color:{TEXTE_DOUX};'
        'text-decoration:underline;">Ne plus recevoir ces messages</a>'
    )


# --- Noël ---

def message_noel(prenom: str, annee: int, depenses_decembre: Decimal) -> MessageFete:
    appel = f"{e(prenom)}, toute" if prenom else "Toute"
    chiffre = (
        section(_chiffre(f"Vos dépenses notées depuis le 1er décembre", _montant(depenses_decembre), ROUGE_NOEL),
                haut=22)
        if depenses_decembre > 0 else ""
    )
    conseils = [
        "<strong>Fixez dès aujourd'hui un montant pour les fêtes</strong>, et notez chaque dépense dans MyNkap "
        "pour savoir où vous en êtes.",
        "<strong>Mettez de côté maintenant l'argent du loyer et des dépenses de janvier</strong>, avant les "
        "sorties et les cadeaux.",
        "<strong>Pour les cadeaux, décidez d'un montant par personne</strong> avant d'aller au marché.",
        "<strong>Évitez d'emprunter pour la fête</strong> : un crédit de décembre se rembourse en janvier, "
        "souvent le mois le plus serré de l'année.",
    ]
    sections = (
        _image(_url_image("noel.jpg"), "Le Père Noël et son sac de cadeaux devant le sapin")
        + _bandeau(ROUGE_NOEL, f"25 décembre {annee}", "Joyeux Noël", "Paix et joie à vous et à vos proches",
                   "#FFFFFF", "&#10022; &#9733; &#10022;")
        + section(
            _paragraphe(
                f"{appel} l'équipe MyNkap vous souhaite un joyeux Noël. Que la fête de la naissance de Jésus "
                "vous apporte la paix, la joie et de bons moments en famille."
            ),
            haut=32,
        )
        + section(
            f'<h2 style="margin:0;font-size:19px;color:{TEXTE};font-weight:800;">Profitez des fêtes, gardez de quoi bien commencer janvier</h2>'
            + _paragraphe(
                "Entre les repas, les cadeaux, les habits des enfants et les voyages au village, la fin d'année "
                "est souvent la période où l'on dépense le plus. Et janvier arrive vite, avec le loyer, la rentrée "
                "et les factures.",
                haut=10,
            ),
            haut=26,
        )
        + chiffre
        + section(_liste_numerotee(conseils, ROUGE_NOEL), haut=24)
        + section(bouton(f"{_base()}/dashboard?tab=transactions", "Noter mes dépenses des fêtes"), haut=10, centre=True)
        + section(_signature(), haut=28, bas=34)
    )
    sujet = f"Joyeux Noël, {prenom}" if prenom else "Joyeux Noël de la part de MyNkap"
    return MessageFete(
        code=f"NOEL-{annee}",
        sujet=sujet,
        html=mise_en_page(sujet, "Profitez des fêtes, et gardez de quoi bien commencer janvier.", sections, _pied()),
        titre_notification="Joyeux Noël",
        message_notification=(
            "Toute l'équipe MyNkap vous souhaite un joyeux Noël. Profitez des fêtes, et pensez à garder "
            "l'argent du loyer et des dépenses de janvier."
        ),
        lien="/dashboard?tab=transactions",
    )


# --- Nouvel An ---

def message_nouvel_an(prenom: str, annee: int, operations_annee_passee: int) -> MessageFete:
    appel = f"{e(prenom)}, toute" if prenom else "Toute"
    chiffre = (
        section(_chiffre(f"Vos opérations notées dans MyNkap en {annee - 1}", f"{operations_annee_passee}", VERT),
                haut=22)
        + section(
            f'<p style="margin:0;font-size:14px;line-height:1.6;color:{TEXTE_DOUX};text-align:center;">'
            "Chacune vous a aidé à mieux voir où va votre argent. Merci de votre confiance.</p>",
            haut=10,
        )
        if operations_annee_passee > 0 else ""
    )
    guide = f"{_base()}/guide"
    lien = f'style="color:{VERT};font-weight:700;"'
    resolutions = [
        f"<strong>Faire un budget chaque mois</strong>, catégorie par catégorie, et le comparer à ce que vous "
        f'dépensez vraiment. <a href="{guide}/faire-un-budget-mensuel" target="_blank" {lien}>La méthode</a>',
        f"<strong>Commencer un fonds d'urgence</strong>, même petit : un premier mois de dépenses de côté évite "
        f'd\'emprunter au premier imprévu. <a href="{guide}/fonds-d-urgence" target="_blank" {lien}>Combien et où</a>',
        f"<strong>Noter chaque dépense, Mobile Money et espèces compris</strong>. C'est l'habitude qui développe le "
        f'plus votre intelligence financière. <a href="{guide}/intelligence-financiere" target="_blank" {lien}>Les 7 habitudes</a>',
    ]
    sections = (
        (_image(_url_image("nouvel-an.jpg"), f"Bonne année {annee}") if annee == ANNEE_IMAGE_NOUVEL_AN else "")
        + _bandeau(VERT_NUIT, "Meilleurs vœux", f"Bonne année {annee}",
                   "Santé, paix et réussite pour vous et votre famille", OR, "&#10022; &#10022; &#10022;")
        + section(
            _paragraphe(
                f"{appel} l'équipe MyNkap vous présente ses meilleurs vœux pour {annee}. Que cette année vous "
                "apporte la santé, la paix pour vous et votre famille, et la réussite dans vos projets."
            ),
            haut=32,
        )
        + chiffre
        + section(
            f'<h2 style="margin:0;font-size:19px;color:{TEXTE};font-weight:800;">Trois résolutions pour vos finances en {annee}</h2>'
            + _paragraphe(
                f"Nous espérons que {annee} sera aussi l'année où vous développez encore votre intelligence "
                "financière. Trois gestes suffisent pour commencer :",
                haut=10,
            ),
            haut=26,
        )
        + section(_liste_numerotee(resolutions, VERT), haut=20)
        + section(bouton(f"{_base()}/dashboard?tab=budgets", "Préparer mon budget de janvier"), haut=10, centre=True)
        + section(
            f'<p style="margin:0;font-size:15px;line-height:1.6;color:{TEXTE};">Bonne et heureuse année {annee},<br>'
            f'<strong style="color:{VERT};">L\'équipe MyNkap</strong></p>',
            haut=28,
            bas=34,
        )
    )
    sujet = f"Bonne année {annee}, {prenom}" if prenom else f"Bonne année {annee} de la part de MyNkap"
    return MessageFete(
        code=f"NOUVEL-AN-{annee}",
        sujet=sujet,
        html=mise_en_page(sujet, f"Nos vœux pour {annee}, et trois résolutions pour vos finances.", sections, _pied()),
        titre_notification=f"Bonne année {annee}",
        message_notification=(
            f"Toute l'équipe MyNkap vous souhaite une bonne année {annee}. Commencez-la en préparant votre "
            "budget de janvier."
        ),
        lien="/dashboard?tab=budgets",
    )


# --- Envoi ---

def _operations_annee(db: Session, id_client: int, annee: int) -> int:
    debut, fin = date(annee, 1, 1), date(annee, 12, 31)
    return (
        db.query(Transaction).filter(
            Transaction.id_client == id_client, Transaction.type.in_(("DEPENSE", "REVENU")),
            Transaction.date >= debut, Transaction.date <= fin,
        ).count()
        + db.query(Transfert).filter(
            Transfert.id_client == id_client, Transfert.date >= debut, Transfert.date <= fin,
        ).count()
    )


def _envoyer_email(destinataire: str, sujet: str, contenu_html: str) -> bool:
    from app.modules.auth import services as auth_services
    return auth_services._envoyer_email_brevo(destinataire, sujet, contenu_html) is not False


def _envoyer_a_tous(db: Session, construire: Callable[[Client], MessageFete]) -> int:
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
        message = construire(client)
        deja = db.query(AstuceEnvoyee).filter_by(id_client=client.id_client, code=message.code).first()
        if deja is not None:
            continue
        # Tracé avant l'envoi : une relance de la tâche ne renvoie jamais.
        db.add(AstuceEnvoyee(id_client=client.id_client, code=message.code, date_envoi=maintenant_utc()))
        db.commit()
        notifications_service.creer_notification_client(
            db, client.id_client, TYPE_NOTIFICATION, message.titre_notification, message.message_notification,
            message.lien,
        )
        _envoyer_email(client.email, message.sujet, message.html)
        envoyes += 1
    return envoyes


def aujourdhui_douala() -> date:
    """Date du jour à Douala : les vœux partent à minuit heure locale, soit
    23h UTC la veille. date.today() sur un serveur en UTC donnerait encore
    le 31 décembre, donc « Bonne année » avec la mauvaise année."""
    return datetime.now(ZoneInfo("Africa/Douala")).date()


def envoyer_voeux_noel(db: Session, aujourdhui: Optional[date] = None) -> int:
    aujourdhui = aujourdhui or aujourdhui_douala()
    debut_decembre = date(aujourdhui.year, 12, 1)
    return _envoyer_a_tous(db, lambda c: message_noel(
        c.first_name or "", aujourdhui.year,
        analyse_service._total_transactions(db, c.id_client, "DEPENSE", debut_decembre, aujourdhui),
    ))


def envoyer_voeux_nouvel_an(db: Session, aujourdhui: Optional[date] = None) -> int:
    aujourdhui = aujourdhui or aujourdhui_douala()
    return _envoyer_a_tous(db, lambda c: message_nouvel_an(
        c.first_name or "", aujourdhui.year, _operations_annee(db, c.id_client, aujourdhui.year - 1),
    ))
