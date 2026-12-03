import io
from datetime import timedelta

from PIL import Image

from app.core.time import maintenant_utc
from app.modules.emails.compte_a_rebours import generer_gif, signer, url_compte_a_rebours

URL = "/api/v1/emails/compte-a-rebours.gif"


def _fin(dans: timedelta) -> int:
    from datetime import datetime
    return int((maintenant_utc() + dans - datetime(1970, 1, 1)).total_seconds())


def test_gif_anime_une_minute_de_decompte():
    image = Image.open(io.BytesIO(generer_gif(_fin(timedelta(minutes=45)))))
    assert image.format == "GIF"
    assert image.n_frames == 60
    assert image.info.get("duration") == 1000
    # Joué une seule fois : pas de boucle qui remonterait le temps.
    assert "loop" not in image.info


def test_gif_code_expire_une_seule_image():
    image = Image.open(io.BytesIO(generer_gif(_fin(-timedelta(minutes=1)))))
    assert image.n_frames == 1


def test_route_publique_sans_cache(client):
    fin = _fin(timedelta(minutes=45))
    reponse = client.get(URL, params={"fin": fin, "sig": signer(fin)})
    assert reponse.status_code == 200
    assert reponse.headers["content-type"] == "image/gif"
    assert "no-store" in reponse.headers["cache-control"]


def test_route_refuse_une_signature_invalide(client):
    fin = _fin(timedelta(minutes=45))
    assert client.get(URL, params={"fin": fin, "sig": "0" * 20}).status_code == 404
    # Signature d'une autre échéance : refusée aussi.
    assert client.get(URL, params={"fin": fin + 3600, "sig": signer(fin)}).status_code == 404


def test_l_email_otp_contient_le_minuteur():
    from app.modules.auth.services import _construire_email_otp
    expiration = maintenant_utc() + timedelta(minutes=45)
    contenu = _construire_email_otp("123456", "Awa", expiration)
    assert url_compte_a_rebours(expiration).replace("&", "&") in contenu
    assert 'alt="Valable 45 minutes"' in contenu
