"""
Compte à rebours animé pour les e-mails (code de vérification).

Un e-mail ne peut exécuter aucun script : le minuteur est donc une image
GIF animée générée À L'OUVERTURE de l'e-mail. Elle part du temps qui reste
réellement à cet instant et décompte seconde par seconde pendant une
minute (60 images) ; rouvrir l'e-mail (ou recharger les images) la
régénère avec le temps restant à jour.

L'URL porte l'échéance et une signature HMAC : personne ne peut faire
générer au serveur un minuteur arbitraire (ni s'en servir comme service
d'images gratuit).
"""
import hashlib
import hmac
import io
from datetime import datetime
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from app.core.config import settings
from app.core.time import maintenant_utc

LARGEUR, HAUTEUR = 360, 110
NB_IMAGES = 60
# Une échéance plus lointaine que ça n'est jamais émise par MyNkap.
ECHEANCE_MAX_SECONDES = 3 * 3600

VERT = (37, 78, 42)
VERT_CLAIR = (234, 242, 235)
ROUGE = (180, 35, 24)
ROUGE_CLAIR = (254, 243, 242)
BLANC = (255, 255, 255)
GRIS = (95, 107, 118)


def signer(fin: int) -> str:
    return hmac.new(
        settings.SECRET_KEY.encode(), f"compte-a-rebours:{fin}".encode(), hashlib.sha256
    ).hexdigest()[:20]


def signature_valide(fin: int, signature: str) -> bool:
    return hmac.compare_digest(signer(fin), signature or "")


def url_compte_a_rebours(expiration: datetime) -> str:
    """URL publique du GIF pour une échéance (datetime UTC naïf, comme partout dans le projet)."""
    fin = int(expiration.timestamp() if expiration.tzinfo else (expiration - datetime(1970, 1, 1)).total_seconds())
    base = settings.BACKEND_URL.rstrip("/")
    return f"{base}{settings.API_V1_STR}/emails/compte-a-rebours.gif?fin={fin}&sig={signer(fin)}"


@lru_cache(maxsize=4)
def _police(taille: int):
    # Police intégrée à Pillow (FreeType) : aucune dépendance aux polices
    # installées sur le serveur.
    return ImageFont.load_default(size=taille)


def _image(secondes: int) -> Image.Image:
    image = Image.new("RGB", (LARGEUR, HAUTEUR), BLANC)
    dessin = ImageDraw.Draw(image)
    # Temps écoulé : 00:00 en rouge (pas de texte « expiré » : la police
    # intégrée à Pillow n'a pas les lettres accentuées).
    secondes = max(0, secondes)
    urgent = secondes < 5 * 60
    couleur = ROUGE if urgent else VERT
    fond = ROUGE_CLAIR if urgent else VERT_CLAIR
    minutes, sec = divmod(secondes, 60)
    largeur_case, ecart = 120, 36
    gauche = (LARGEUR - (2 * largeur_case + ecart)) / 2
    for i, (valeur, unite) in enumerate(((minutes, "minutes"), (sec, "secondes"))):
        x = gauche + i * (largeur_case + ecart)
        dessin.rounded_rectangle((x, 6, x + largeur_case, 80), radius=14, fill=fond, outline=couleur, width=2)
        dessin.text((x + largeur_case / 2, 44), f"{valeur:02d}", font=_police(44), fill=couleur, anchor="mm")
        dessin.text((x + largeur_case / 2, 97), unite, font=_police(15), fill=GRIS, anchor="mm")
    dessin.text((LARGEUR / 2, 43), ":", font=_police(44), fill=couleur, anchor="mm")
    return image


def generer_gif(fin: int, maintenant: datetime | None = None) -> bytes:
    maintenant = maintenant or maintenant_utc()
    restant = int(fin - (maintenant - datetime(1970, 1, 1)).total_seconds())
    restant = max(0, min(restant, ECHEANCE_MAX_SECONDES))
    images = [_image(restant - i) for i in range(min(NB_IMAGES, restant + 1))]
    tampon = io.BytesIO()
    # Pas de paramètre `loop` : l'animation ne se joue qu'une fois et
    # s'arrête sur la dernière seconde affichée (en boucle, elle
    # remonterait le temps à chaque tour).
    images[0].save(
        tampon, format="GIF", save_all=True, append_images=images[1:], duration=1000, optimize=True,
    )
    return tampon.getvalue()
