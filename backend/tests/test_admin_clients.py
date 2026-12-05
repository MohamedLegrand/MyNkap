from decimal import Decimal
import pytest
from app.core.security import create_access_token, get_password_hash
from app.modules.audit.models import AuditLog
from app.modules.notifications.models import Notification
from app.modules.auth.models import Administrateur, Client, PendingInscription, RefreshToken
from tests.conftest import se_connecter, TestingSessionLocal

def _create_admin(db_session, username="superadmin", email="admin@mynkap.cm", password="adminpassword123", niveau_acces=1):
    admin = Administrateur(
        username=username,
        email=email,
        mot_de_passe=get_password_hash(password),
        niveau_acces=niveau_acces,
        est_actif=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    
    token = create_access_token(subject=admin.id_administrateur)
    return admin, {"Authorization": f"Bearer {token}"}

def _register_client(client, email="client1@example.com", mot_de_passe="clientpassword123", first_name="Paul", last_name="Biya", phone="+237699999999", db_session=None):
    """
    Inscrit ET confirme immédiatement un client : /auth/register ne crée
    plus le Client directement (voir test_auth.py), seule la validation
    du code OTP le fait (auth.services.confirmer_inscription) — on la
    déclenche donc ici avec le vrai code, pour renvoyer {id_client, email}
    d'un client réellement existant (db_session facultatif, StaticPool
    partage la même connexion que celle de l'app — même principe que
    tests.conftest.se_connecter).
    """
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "mot_de_passe": mot_de_passe,
            "first_name": first_name,
            "last_name": last_name,
            "phone": phone,
        },
    )
    assert res.status_code == 201

    session = db_session or TestingSessionLocal()
    try:
        pending = session.query(PendingInscription).filter(PendingInscription.email == email).first()
        verif = client.post("/api/v1/auth/verify-otp", json={"email": email, "code": pending.otp_code})
        assert verif.status_code == 200

        db_client = session.query(Client).filter(Client.email == email).first()
        id_client = db_client.id_client
    finally:
        if db_session is None:
            session.close()

    return {"id_client": id_client, "email": email}

def test_admin_routes_forbidden_for_clients_and_guests(client, db_session):
    # 1. Accès invité sans token -> 401
    res_guest = client.get("/api/v1/admin/clients")
    assert res_guest.status_code == 401

    # 2. Accès avec token d'un simple client -> 403
    _register_client(client, "simple.client@example.com")
    login_res = se_connecter(client, "simple.client@example.com", "clientpassword123").json()
    client_headers = {"Authorization": f"Bearer {login_res['access_token']}"}

    res_client = client.get("/api/v1/admin/clients", headers=client_headers)
    assert res_client.status_code == 403

def test_admin_lister_et_filtrer_clients(client, db_session):
    _, admin_headers = _create_admin(db_session)
    
    _register_client(client, "alice@mynkap.cm", first_name="Alice", last_name="Nguemo", phone="+237670000001")
    _register_client(client, "bob@mynkap.cm", first_name="Bob", last_name="Mbida", phone="+237670000002")

    # Lister tous les clients
    res = client.get("/api/v1/admin/clients", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2

    # Recherche par terme "Alice"
    res_search = client.get("/api/v1/admin/clients?q=Alice", headers=admin_headers)
    assert res_search.status_code == 200
    search_data = res_search.json()
    assert search_data["total"] == 1
    assert search_data["items"][0]["email"] == "alice@mynkap.cm"

def test_admin_recherche_clients_nom_complet_et_telephone(client, db_session):
    _, admin_headers = _create_admin(db_session)
    _register_client(client, "awa@mynkap.cm", first_name="Awa", last_name="Biyick", phone="+237655500393")
    _register_client(client, "eric@mynkap.cm", first_name="Eric", last_name="Tchana", phone="+237670000002")

    def emails(q):
        res = client.get("/api/v1/admin/clients", params={"q": q}, headers=admin_headers)
        assert res.status_code == 200
        return sorted(c["email"] for c in res.json()["items"])

    # Nom complet, dans les deux ordres, casse ignorée
    assert emails("awa biyick") == ["awa@mynkap.cm"]
    assert emails("Biyick Awa") == ["awa@mynkap.cm"]
    # Téléphone tapé avec espaces et 0 initial
    assert emails("0655 50 03 93") == ["awa@mynkap.cm"]
    assert emails("655-500") == ["awa@mynkap.cm"]
    # Aucun résultat
    assert emails("inconnu") == []

    res = client.get("/api/v1/admin/clients", params={"page": 1, "page_size": 1}, headers=admin_headers)
    assert res.json()["total"] == 2 and len(res.json()["items"]) == 1

def test_admin_obtenir_detail_client(client, db_session):
    _, admin_headers = _create_admin(db_session)
    client_data = _register_client(client, "detail.test@mynkap.cm")

    id_client = client_data["id_client"]
    res = client.get(f"/api/v1/admin/clients/{id_client}", headers=admin_headers)
    assert res.status_code == 200
    detail = res.json()
    assert detail["id_client"] == id_client
    assert detail["email"] == "detail.test@mynkap.cm"
    # Le compte Abonnement est créé automatiquement à l'inscription (voir
    # comptes.service.creer_compte_abonnement).
    assert detail["nombre_comptes_financiers"] == 1

def test_admin_desactiver_et_reactiver_client_avec_audit(client, db_session):
    admin, admin_headers = _create_admin(db_session, username="admin_status", niveau_acces=2)
    client_data = _register_client(client, "suspend.test@mynkap.cm")
    id_client = client_data["id_client"]

    # Connexion du client pour générer des tokens
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "suspend.test@mynkap.cm", "mot_de_passe": "clientpassword123"}
    ).json()

    # 1. Désactivation par l'Admin
    res_deact = client.patch(
        f"/api/v1/admin/clients/{id_client}/status",
        json={"est_actif": False, "raison": "Suspicion de fraude"},
        headers=admin_headers,
    )
    assert res_deact.status_code == 200
    assert res_deact.json()["est_actif"] is False

    # Vérification de l'AuditLog
    log_deact = db_session.query(AuditLog).filter(
        AuditLog.action == "ADMIN_SUSPENDRE_CLIENT",
        AuditLog.id_ressource == id_client
    ).first()
    assert log_deact is not None
    assert log_deact.donnees_apres["raison"] == "Suspicion de fraude"

    # Vérification du blocage de connexion du client désactivé
    login_attempt = client.post(
        "/api/v1/auth/login",
        json={"email": "suspend.test@mynkap.cm", "mot_de_passe": "clientpassword123"}
    )
    assert login_attempt.status_code == 400

    # 2. Réactivation par l'Admin
    res_react = client.patch(
        f"/api/v1/admin/clients/{id_client}/status",
        json={"est_actif": True, "raison": "Litige résolu"},
        headers=admin_headers,
    )
    assert res_react.status_code == 200
    assert res_react.json()["est_actif"] is True

    # AuditLog de réactivation
    log_react = db_session.query(AuditLog).filter(
        AuditLog.action == "ADMIN_ACTIVER_CLIENT",
        AuditLog.id_ressource == id_client
    ).first()
    assert log_react is not None

def test_admin_reinitialiser_mot_de_passe_client(client, db_session):
    _, admin_headers = _create_admin(db_session, username="admin_reset", niveau_acces=2)
    client_data = _register_client(client, "reset.test@mynkap.cm", mot_de_passe="ancienmdp123")
    id_client = client_data["id_client"]

    # Réinitialisation par l'admin
    res_reset = client.post(
        f"/api/v1/admin/clients/{id_client}/reset-password",
        headers=admin_headers,
    )
    assert res_reset.status_code == 200
    reset_data = res_reset.json()
    assert "mot_de_passe_temporaire" in reset_data
    tmp_password = reset_data["mot_de_passe_temporaire"]

    # Connexion avec l'ancien mot de passe échoue
    fail_login = se_connecter(client, "reset.test@mynkap.cm", "ancienmdp123")
    assert fail_login.status_code == 400

    # Connexion avec le nouveau mot de passe temporaire réussit
    success_login = se_connecter(client, "reset.test@mynkap.cm", tmp_password)
    assert success_login.status_code == 200

    # Vérification AuditLog
    log_reset = db_session.query(AuditLog).filter(
        AuditLog.action == "ADMIN_REINITIALISER_MDP_CLIENT",
        AuditLog.id_ressource == id_client
    ).first()
    assert log_reset is not None

    # Le client est alerté (voir admin.service.reinitialiser_mot_de_passe_client) :
    # sans ce signal, il ne découvrirait la réinitialisation qu'en échouant
    # à se connecter, sans savoir si c'est légitime ou un admin compromis.
    notification = db_session.query(Notification).filter(
        Notification.id_utilisateur == id_client,
        Notification.type == "MDP_REINITIALISE_ADMIN",
    ).first()
    assert notification is not None


def test_admin_niveau1_ne_peut_pas_toucher_au_statut_ou_mdp_dun_client(client, db_session):
    """
    changer_statut_client (suspendre/désactiver) et
    reinitialiser_mot_de_passe_client (prise de contrôle complète du
    compte : mot de passe en clair renvoyé) exigent niveau 2+, comme les
    autres actions à fort impact de ce module (forcer un abonnement,
    valider un paiement...) — un admin niveau 1 (Support) ne doit pouvoir
    ni suspendre un client, ni réinitialiser son mot de passe.
    """
    _, l1_headers = _create_admin(db_session, username="clientl1", email="clientl1@mynkap.cm", niveau_acces=1)
    infos = _register_client(client, "cible.niveau1@example.com")
    id_client = infos["id_client"]

    res_status = client.patch(
        f"/api/v1/admin/clients/{id_client}/status",
        json={"est_actif": False, "raison": "test"},
        headers=l1_headers,
    )
    assert res_status.status_code == 403

    res_reset = client.post(
        f"/api/v1/admin/clients/{id_client}/reset-password",
        headers=l1_headers,
    )
    assert res_reset.status_code == 403


def test_admin_desactiver_distinct_de_suspendre(client, db_session):
    admin, admin_headers = _create_admin(db_session, username="admin_desact", niveau_acces=2)
    infos = _register_client(client, "desact@example.com", db_session=db_session)
    id_client = infos["id_client"]
    url = f"/api/v1/admin/clients/{id_client}/status"

    res = client.patch(url, json={"statut": "SUSPENDU", "raison": "Litige"}, headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["est_actif"] is False

    res = client.patch(url, json={"statut": "DESACTIVE", "raison": "Fermeture demandée"}, headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["est_actif"] is False
    detail = client.get(f"/api/v1/admin/clients/{id_client}", headers=admin_headers).json()
    assert detail["statut_compte"] == "DESACTIVE"

    kpis = client.get("/api/v1/admin/kpis", headers=admin_headers).json()["clients"]
    assert kpis["clients_desactives"] == 1
    assert kpis["clients_suspendus"] == 0

    action = db_session.query(AuditLog).filter(AuditLog.action == "ADMIN_DESACTIVER_CLIENT").first()
    assert action is not None

    # Connexion refusée tant que le compte n'est pas réactivé.
    assert se_connecter(client, "desact@example.com", "clientpassword123").status_code in (400, 401)

    res = client.patch(url, json={"statut": "ACTIF"}, headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["est_actif"] is True
    assert client.get(f"/api/v1/admin/clients/{id_client}", headers=admin_headers).json()["statut_compte"] == "ACTIF"


def test_admin_statut_client_sans_donnee_rejete(client, db_session):
    admin, admin_headers = _create_admin(db_session, username="admin_vide", niveau_acces=2)
    infos = _register_client(client, "vide@example.com", db_session=db_session)
    res = client.patch(f"/api/v1/admin/clients/{infos['id_client']}/status", json={}, headers=admin_headers)
    assert res.status_code == 422
