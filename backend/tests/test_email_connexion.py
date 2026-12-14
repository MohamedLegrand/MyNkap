"""E-mail « Nouvelle connexion détectée » à chaque connexion d'un client."""
from datetime import datetime

from app.modules.auth import services
from tests.conftest import se_connecter

UA_ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; SM-A145F) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Mobile Safari/537.36"
)


def test_connexion_envoie_l_email_avec_appareil_ip_et_heure(client, monkeypatch):
    client.post("/api/v1/auth/register", json={
        "email": "awa@test.cm", "mot_de_passe": "motdepasse123", "first_name": "Awa",
        "last_name": "B", "phone": "+237690000000",
    })
    se_connecter(client, "awa@test.cm", "motdepasse123")  # confirme l'inscription

    envoyes = []
    monkeypatch.setattr(services, "_envoyer_email_brevo", lambda dest, sujet, html: envoyes.append((dest, sujet, html)))
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "awa@test.cm", "mot_de_passe": "motdepasse123"},
        headers={"User-Agent": UA_ANDROID},
    )
    assert res.status_code == 200

    (dest, sujet, html), = envoyes
    assert dest == "awa@test.cm" and sujet == "Nouvelle connexion à votre compte MyNkap"
    assert "Bonjour Awa," in html and "Chrome sur Android" in html
    assert "Ce n&#x27;est pas moi : changer mon mot de passe" in html and "/forgot-password" in html


def test_mauvais_mot_de_passe_n_envoie_rien(client, monkeypatch):
    envoyes = []
    monkeypatch.setattr(services, "_envoyer_email_brevo", lambda *a: envoyes.append(a))
    client.post("/api/v1/auth/login", json={"email": "inconnu@test.cm", "mot_de_passe": "faux12345"})
    assert envoyes == []


def test_decrire_appareil():
    assert services.decrire_appareil(UA_ANDROID) == "Chrome sur Android"
    assert services.decrire_appareil(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/18.1 Mobile/15E148 Safari/604.1"
    ) == "Safari sur iPhone"
    assert services.decrire_appareil(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
    ) == "Edge sur Windows"
    assert services.decrire_appareil("Dart/3.6 (dart:io)") == "Application MyNkap"
    assert services.decrire_appareil(None) == "Appareil inconnu"


def test_heure_de_douala():
    assert services.heure_douala(datetime(2026, 12, 14, 20, 5)) == "lundi 14 décembre 2026 à 21:05"
