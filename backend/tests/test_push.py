from app.core.config import settings
from app.core.security import create_access_token, get_password_hash
from app.modules.auth.models import Client
from app.modules.notifications import service as notifications_service
from app.modules.push import service
from app.modules.push.models import AppareilPush

TOKEN_A = "jeton-firebase-telephone-a-0123456789"
TOKEN_B = "jeton-firebase-telephone-b-0123456789"


def _client(db, email="push@example.com"):
    client = Client(
        email=email, mot_de_passe=get_password_hash("motdepasse123"), first_name="Awa", last_name="B",
        phone="+237600000000", est_actif=True, email_verifie=True,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return client, {"Authorization": f"Bearer {create_access_token(subject=client.id_client)}"}


def _configurer(monkeypatch, envois, resultat="ok"):
    monkeypatch.setattr(settings, "FCM_PROJECT_ID", "mynkap-test")
    monkeypatch.setattr(settings, "FCM_SERVICE_ACCOUNT_FILE", "/inexistant.json")
    monkeypatch.setattr(service, "_envoyer_fcm", lambda token, titre, message, donnees: envois.append((token, titre, donnees)) or resultat)


def test_enregistrer_et_retirer_un_appareil(client, db_session):
    awa, headers = _client(db_session)
    assert client.post("/api/v1/push/appareils", json={"token": TOKEN_A, "plateforme": "android"}, headers=headers).status_code == 204
    # Idempotent : réenregistrer le même téléphone ne crée pas de doublon.
    client.post("/api/v1/push/appareils", json={"token": TOKEN_A, "plateforme": "android"}, headers=headers)
    assert db_session.query(AppareilPush).filter_by(id_client=awa.id_client).count() == 1

    assert client.post("/api/v1/push/appareils/retirer", json={"token": TOKEN_A}, headers=headers).status_code == 204
    assert db_session.query(AppareilPush).count() == 0


def test_un_telephone_qui_change_de_compte(client, db_session):
    _, headers_a = _client(db_session, "a@example.com")
    b, headers_b = _client(db_session, "b@example.com")
    client.post("/api/v1/push/appareils", json={"token": TOKEN_A, "plateforme": "android"}, headers=headers_a)
    client.post("/api/v1/push/appareils", json={"token": TOKEN_A, "plateforme": "android"}, headers=headers_b)
    assert db_session.query(AppareilPush).one().id_client == b.id_client


def test_sans_firebase_aucun_push_mais_notification_creee(db_session, monkeypatch):
    awa, _ = _client(db_session)
    db_session.add(AppareilPush(id_client=awa.id_client, token=TOKEN_A, plateforme="android"))
    db_session.commit()
    appels = []
    monkeypatch.setattr(service, "_envoyer_fcm", lambda *a: appels.append(a) or "ok")
    notifications_service.creer_notification_client(db_session, awa.id_client, "TEST", "Titre", "Message")
    assert appels == []


def test_chaque_notification_part_aussi_en_push(db_session, monkeypatch):
    awa, _ = _client(db_session)
    db_session.add_all([
        AppareilPush(id_client=awa.id_client, token=TOKEN_A, plateforme="android"),
        AppareilPush(id_client=awa.id_client, token=TOKEN_B, plateforme="android"),
    ])
    db_session.commit()
    envois = []
    _configurer(monkeypatch, envois)
    notifications_service.creer_notification_client(db_session, awa.id_client, "BUDGET_80", "Budget", "80 %", "/budgets")
    assert {t for t, _, _ in envois} == {TOKEN_A, TOKEN_B}
    assert envois[0][2] == {"lien": "/budgets", "type": "BUDGET_80"}


def test_jeton_d_une_application_desinstallee_est_oublie(db_session, monkeypatch):
    awa, _ = _client(db_session)
    db_session.add(AppareilPush(id_client=awa.id_client, token=TOKEN_A, plateforme="android"))
    db_session.commit()
    _configurer(monkeypatch, [], resultat="jeton_invalide")
    assert service.envoyer_push(db_session, awa.id_client, "T", "M") == 0
    assert db_session.query(AppareilPush).count() == 0


def test_routes_reservees_aux_clients_connectes(client):
    assert client.post("/api/v1/push/appareils", json={"token": TOKEN_A, "plateforme": "android"}).status_code == 401
