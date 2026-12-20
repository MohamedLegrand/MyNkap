"""
Mise en page commune des e-mails MyNkap (code de vérification, mot de
passe oublié, relances d'inactivité).

HTML d'e-mail, pas de page web : mise en page en tableaux et styles en
ligne uniquement (Gmail, Outlook et la plupart des applis mobiles ignorent
<style>, flexbox et les feuilles externes), largeur max 600 px, images
hébergées publiquement (une messagerie ne peut pas charger localhost).
Toute donnée venant d'un utilisateur est échappée par l'appelant ou ici
avant insertion.
"""
import html
from typing import Optional

from app.core.config import settings

VERT = "#254E2A"
VERT_CLAIR = "#EAF2EB"
OR = "#C9A227"
TEXTE = "#1F2933"
TEXTE_DOUX = "#5F6B76"
FOND = "#F3F5F2"
BORDURE = "#E3E8E2"
POLICE = "'Segoe UI', Roboto, Helvetica, Arial, sans-serif"

e = html.escape


def bouton(lien: str, texte: str) -> str:
    return (
        '<table role="presentation" cellspacing="0" cellpadding="0" border="0" align="center" style="margin:0 auto;">'
        f'<tr><td align="center" bgcolor="{VERT}" style="border-radius:10px;">'
        f'<a href="{lien}" target="_blank" style="display:inline-block;padding:15px 34px;font-family:{POLICE};'
        f'font-size:16px;font-weight:700;color:#ffffff;text-decoration:none;border-radius:10px;">{e(texte)}</a>'
        "</td></tr></table>"
    )


def encadre(contenu_html: str, couleur: str = OR, fond: str = "#FBF8EC") -> str:
    """Encadré avec une barre de couleur à gauche (astuce, avertissement)."""
    return (
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" '
        f'style="border-left:4px solid {couleur};background-color:{fond};border-radius:0 10px 10px 0;">'
        f'<tr><td style="padding:14px 16px;font-family:{POLICE};font-size:14px;line-height:1.6;color:{TEXTE};">'
        f"{contenu_html}</td></tr></table>"
    )


def section(contenu_html: str, haut: int = 0, bas: int = 0, centre: bool = False) -> str:
    alignement = "text-align:center;" if centre else ""
    return (
        f'<tr><td style="padding:{haut}px 36px {bas}px;font-family:{POLICE};{alignement}">'
        f"{contenu_html}</td></tr>"
    )


def entete(badge: str, titre: str, paragraphe_html: str) -> str:
    """Étiquette, titre et premier paragraphe — textes déjà sûrs ou échappés ici."""
    return section(
        f'<span style="display:inline-block;background-color:{VERT_CLAIR};color:{VERT};font-size:12px;'
        f'font-weight:700;padding:6px 12px;border-radius:999px;">{e(badge)}</span>'
        f'<h1 style="margin:18px 0 12px;font-size:25px;line-height:1.3;color:{TEXTE};font-weight:800;">{e(titre)}</h1>'
        f'<p style="margin:0;font-size:16px;line-height:1.65;color:{TEXTE};">{paragraphe_html}</p>',
        haut=34,
        bas=8,
    )


def mise_en_page(sujet: str, preheader: str, sections_html: str, pied_html: Optional[str] = None) -> str:
    """
    Squelette commun : logo, carte blanche à bande verte contenant
    `sections_html` (des <tr>, voir section()/entete()), pied de page.
    """
    base = settings.FRONTEND_URL.rstrip("/")
    pied = pied_html if pied_html is not None else "Vous recevez cet e-mail car vous utilisez MyNkap."
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="supported-color-schemes" content="light">
<title>{e(sujet)}</title>
</head>
<body style="margin:0;padding:0;background-color:{FOND};">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;mso-hide:all;">{e(preheader)}&#8199;&#65279;&#847;&#8199;&#65279;&#847;&#8199;&#65279;&#847;</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" bgcolor="{FOND}" style="background-color:{FOND};">
<tr><td align="center" style="padding:28px 12px;">

<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="max-width:600px;">
  <tr><td align="center" style="padding:0 0 18px;">
    <a href="{base}" target="_blank"><img src="{settings.EMAIL_LOGO_URL}" width="110" alt="MyNkap" style="display:block;width:110px;height:auto;border:0;"></a>
  </td></tr>

  <tr><td bgcolor="#ffffff" style="background-color:#ffffff;border-radius:18px;border:1px solid {BORDURE};">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
      <tr><td bgcolor="{VERT}" style="background-color:{VERT};height:6px;line-height:6px;font-size:0;border-radius:18px 18px 0 0;">&nbsp;</td></tr>
      {sections_html}
    </table>
  </td></tr>

  <tr><td align="center" style="padding:22px 20px 0;font-family:{POLICE};font-size:12px;line-height:1.7;color:{TEXTE_DOUX};">
    <strong style="color:{VERT};">MyNkap</strong> &middot; Budget et Mobile Money en FCFA<br>
    {pied}
  </td></tr>
</table>

</td></tr>
</table>
</body>
</html>"""


# --- Code de vérification (OTP) ---

def email_code_verification(code: str, prenom: Optional[str], validite_minutes: int,
                            url_minuteur: Optional[str] = None,
                            titre: str = "Votre code de vérification",
                            consigne: str = "saisissez ce code dans MyNkap pour confirmer votre adresse e-mail.",
                            sujet: str = "Votre code de vérification MyNkap") -> str:
    salutation = f"Bonjour {e(prenom)}," if prenom else "Bonjour,"
    chiffres = "".join(
        f'<td align="center" style="width:46px;height:58px;background-color:#ffffff;border:2px solid {VERT};'
        f'border-radius:10px;font-family:\'Courier New\',Courier,monospace;font-size:30px;font-weight:800;'
        f'color:{VERT};">{e(chiffre)}</td><td style="width:8px;font-size:0;">&nbsp;</td>'
        for chiffre in code
    )
    sections = (
        entete(
            "Vérification",
            titre,
            f"{salutation} {e(consigne)}",
        )
        + section(
            f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" bgcolor="{VERT_CLAIR}" '
            f'style="background-color:{VERT_CLAIR};border-radius:14px;"><tr><td align="center" style="padding:24px 12px;">'
            '<table role="presentation" cellspacing="0" cellpadding="0" border="0" align="center"><tr>'
            f"{chiffres}</tr></table>"
            # Version texte du code, sélectionnable d'un bloc pour le copier.
            f'<p style="margin:16px 0 0;font-size:13px;color:{TEXTE_DOUX};">Code à copier : '
            f'<strong style="font-size:16px;letter-spacing:3px;color:{TEXTE};">{e(code)}</strong></p>'
            "</td></tr></table>",
            haut=22,
            bas=6,
            centre=True,
        )
        + section(
            f'<p style="margin:0 0 10px;font-size:13px;font-weight:700;color:{TEXTE_DOUX};">'
            "Temps restant pour utiliser ce code</p>"
            # Le GIF décompte en direct à l'ouverture ; le texte alternatif
            # prend le relais si la messagerie bloque les images.
            + (
                f'<img src="{url_minuteur}" width="360" alt="Valable {validite_minutes} minutes" '
                'style="display:block;margin:0 auto;width:100%;max-width:360px;height:auto;border:0;">'
                f'<p style="margin:8px 0 0;font-size:12px;color:{TEXTE_DOUX};">'
                f"Le code expire {validite_minutes} minutes après l'envoi de cet e-mail.</p>"
                if url_minuteur
                else f'<p style="margin:0;font-size:15px;font-weight:700;color:{VERT};">Valable {validite_minutes} minutes</p>'
            ),
            haut=18,
            bas=0,
            centre=True,
        )
        + section(
            encadre(
                '<strong>Pour votre sécurité :</strong> ne communiquez jamais ce code, même à quelqu\'un qui '
                "se présente comme un membre de l'équipe MyNkap. Nous ne vous le demanderons jamais.",
                couleur="#B54708",
                fond="#FEF6EE",
            ),
            haut=20,
            bas=34,
        )
    )
    return mise_en_page(
        sujet,
        f"Votre code : {code}, valable {validite_minutes} minutes.",
        sections,
        "Vous n'êtes pas à l'origine de cette demande ? Ignorez simplement cet e-mail.",
    )


# --- Mot de passe oublié ---

def email_reinitialisation(lien: str, prenom: Optional[str], validite_minutes: int) -> str:
    salutation = f"Bonjour {e(prenom)}," if prenom else "Bonjour,"
    sections = (
        entete(
            "Sécurité du compte",
            "Réinitialisez votre mot de passe",
            f"{salutation} vous avez demandé à changer le mot de passe de votre compte MyNkap. "
            "Cliquez sur le bouton ci-dessous pour en choisir un nouveau.",
        )
        + section(
            bouton(lien, "Choisir un nouveau mot de passe")
            + f'<p style="margin:14px 0 0;font-size:13px;color:{TEXTE_DOUX};">Ce lien est valable {validite_minutes} minutes.</p>',
            haut=26,
            bas=6,
            centre=True,
        )
        + section(
            encadre(
                "<strong>Ce n'est pas vous ?</strong> Ignorez cet e-mail : votre mot de passe actuel reste valable "
                "et personne ne peut le changer sans ce lien.",
                couleur="#B54708",
                fond="#FEF6EE",
            ),
            haut=22,
            bas=34,
        )
    )
    return mise_en_page(
        "Réinitialisation de votre mot de passe MyNkap",
        f"Lien valable {validite_minutes} minutes pour choisir un nouveau mot de passe.",
        sections,
    )


# --- Nouvelle connexion ---

def email_nouvelle_connexion(prenom: Optional[str], quand: str, appareil: str, adresse_ip: Optional[str],
                             lien_mot_de_passe: str) -> str:
    """Alerte envoyée à chaque connexion réussie, comme le font les banques :
    le client reconnaît sa connexion, ou réagit tout de suite."""
    salutation = f"Bonjour {e(prenom)}," if prenom else "Bonjour,"
    lignes = [("Date et heure", quand), ("Appareil", appareil), ("Adresse IP", adresse_ip or "inconnue")]
    details = "".join(
        f'<tr><td style="padding:11px 16px;font-family:{POLICE};font-size:13px;color:{TEXTE_DOUX};'
        f'border-bottom:1px solid #FFFFFF;width:38%;">{e(libelle)}</td>'
        f'<td style="padding:11px 16px;font-family:{POLICE};font-size:14px;font-weight:700;color:{TEXTE};'
        f'border-bottom:1px solid #FFFFFF;">{e(valeur)}</td></tr>'
        for libelle, valeur in lignes
    )
    sections = (
        entete(
            "Sécurité du compte",
            "Nouvelle connexion détectée",
            f"{salutation} quelqu'un vient de se connecter à votre compte MyNkap. Si c'est vous, "
            "vous n'avez rien à faire.",
        )
        + section(
            f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" '
            f'bgcolor="{VERT_CLAIR}" style="background-color:{VERT_CLAIR};border-radius:12px;">{details}</table>',
            haut=22,
            bas=4,
        )
        + section(
            encadre(
                "<strong>Ce n'est pas vous ?</strong> Changez votre mot de passe tout de suite : la personne "
                "connectée ne pourra plus utiliser l'ancien. Ne communiquez jamais votre mot de passe, même à "
                "quelqu'un qui se présente comme MyNkap.",
                couleur="#B54708",
                fond="#FEF6EE",
            ),
            haut=22,
        )
        + section(bouton(lien_mot_de_passe, "Ce n'est pas moi : changer mon mot de passe"), haut=24, bas=34, centre=True)
    )
    return mise_en_page(
        "Nouvelle connexion à votre compte MyNkap",
        f"Connexion le {quand} depuis {appareil}.",
        sections,
        "Vous recevez cet e-mail à chaque connexion à votre compte MyNkap, pour votre sécurité.",
    )
