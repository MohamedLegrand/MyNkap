from datetime import timedelta

import pytest

from app.core.security import create_access_token, get_password_hash
from app.core.time import maintenant_utc
from app.modules.auth.models import Administrateur, Client
from app.modules.relances import service
from app.modules.plans.models import Abonnement, Plan
from app.modules.relances.models import RelanceInactivite
from app.modules.transactions.models import Transaction


@pytest.fixture()
def emails(monkeypatch):
    envoyes = []
    monkeypatch.setattr(service, "_envoyer_email", lambda dest, sujet, contenu: envoyes.append((dest, sujet, contenu)) or True)
    return envoyes


def _client(db, email="inactif@example.com", inscrit_il_y_a=0, actif_il_y_a=None, **champs):
    maintenant = maintenant_utc()
    champs = {"est_actif": True, "email_verifie": True, "first_name": "Awa", **champs}
    client = Client(
        email=email,
        mot_de_passe=get_password_hash("motdepasse123"),
        last_name="Biyick",
        phone="+237600000000",
        date_creation=maintenant - timedelta(days=inscrit_il_y_a),
        derniere_activite=None if actif_il_y_a is None else maintenant - timedelta(days=actif_il_y_a),
        **champs,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def _vieillir_relances(db, client, jours):
    for relance in db.query(RelanceInactivite).filter_by(id_client=client.id_client):
        relance.date_envoi -= timedelta(days=jours)
    db.commit()


def test_pas_de_relance_avant_3_jours(db_session, emails):
    _client(db_session, inscrit_il_y_a=2)
    assert service.envoyer_relances_inactivite(db_session) == 0
    assert emails == []


def test_premiere_relance_a_j3_avec_lien_questionnaire(db_session, emails):
    client = _client(db_session, inscrit_il_y_a=3)
    assert service.envoyer_relances_inactivite(db_session) == 1

    relance = db_session.query(RelanceInactivite).one()
    assert relance.numero == 1
    dest, _, contenu = emails[0]
    assert dest == client.email
    assert f"/retour?token={relance.token}" in contenu
    assert "stop=1" in contenu

    # Rien de plus le lendemain : la relance 1 est déjà partie.
    assert service.envoyer_relances_inactivite(db_session) == 0


def test_deuxieme_et_derniere_relance(db_session, emails):
    client = _client(db_session, inscrit_il_y_a=4)
    service.envoyer_relances_inactivite(db_session)

    # J+10 depuis l'inscription et 7 jours depuis la relance 1.
    client.date_creation -= timedelta(days=7)
    db_session.commit()
    _vieillir_relances(db_session, client, 7)
    assert service.envoyer_relances_inactivite(db_session) == 1
    assert [r.numero for r in db_session.query(RelanceInactivite).order_by(RelanceInactivite.numero)] == [1, 2]

    # Plus jamais rien ensuite pour cette période d'inactivité.
    client.date_creation -= timedelta(days=60)
    db_session.commit()
    _vieillir_relances(db_session, client, 60)
    assert service.envoyer_relances_inactivite(db_session) == 0


def test_comptes_existants_pas_spammes_le_premier_jour(db_session, emails):
    # Inscrit il y a 6 mois, jamais actif : relance 1 aujourd'hui, mais la 2
    # n'arrive qu'une semaine plus tard, pas la nuit suivante.
    client = _client(db_session, inscrit_il_y_a=180)
    assert service.envoyer_relances_inactivite(db_session) == 1
    _vieillir_relances(db_session, client, 1)
    assert service.envoyer_relances_inactivite(db_session) == 0


def test_client_revenu_puis_reparti_recommence_un_cycle(db_session, emails):
    client = _client(db_session, inscrit_il_y_a=30)
    service.envoyer_relances_inactivite(db_session)
    _vieillir_relances(db_session, client, 20)

    # A ressaisi une dépense il y a 5 jours (après la relance), puis plus
    # rien : nouveau cycle.
    _operations(db_session, client, 1, il_y_a=5)
    assert service.envoyer_relances_inactivite(db_session) == 1
    assert db_session.query(RelanceInactivite).filter_by(numero=1).count() == 2


@pytest.mark.parametrize(
    "champs",
    [
        {"est_actif": False},
        {"statut_compte": "SUSPENDU"},
        {"email_verifie": False},
        {"relances_desactivees": True},
    ],
)
def test_comptes_exclus(db_session, emails, champs):
    _client(db_session, inscrit_il_y_a=30, **champs)
    assert service.envoyer_relances_inactivite(db_session) == 0


def test_client_qui_saisit_encore_non_relance(db_session, emails):
    client = _client(db_session, inscrit_il_y_a=60, actif_il_y_a=1)
    _operations(db_session, client, 1, il_y_a=1)
    assert service.envoyer_relances_inactivite(db_session) == 0


def test_client_qui_se_connecte_sans_rien_saisir_est_relance(db_session, emails):
    # Se connecte tous les jours, mais n'a jamais rien enregistré.
    _client(db_session, inscrit_il_y_a=10, actif_il_y_a=0)
    assert service.envoyer_relances_inactivite(db_session) == 1
    assert db_session.query(RelanceInactivite).one().profil == "JAMAIS_COMMENCE"


def test_client_qui_se_connecte_mais_ne_saisit_plus_est_relance(db_session, emails):
    # A saisi 3 opérations il y a 20 jours, se connecte encore hier, mais
    # n'enregistre plus rien.
    client = _client(db_session, inscrit_il_y_a=30, actif_il_y_a=1)
    _operations(db_session, client, 3, il_y_a=20)
    assert service.envoyer_relances_inactivite(db_session) == 1
    relance = db_session.query(RelanceInactivite).one()
    assert relance.profil == "ARRETE_TOT"
    assert "Dernière saisie" in emails[0][2]


def test_recurrences_automatiques_ne_comptent_pas_comme_saisie(db_session, emails):
    client = _client(db_session, inscrit_il_y_a=30)
    _operations(db_session, client, 0, recurrentes=4, il_y_a=0)
    assert service.envoyer_relances_inactivite(db_session) == 1


def test_une_requete_authentifiee_note_l_activite(client, db_session):
    inactif = _client(db_session, inscrit_il_y_a=30)
    token = create_access_token(subject=inactif.id_client)
    reponse = client.get("/api/v1/avis/moi", headers={"Authorization": f"Bearer {token}"})
    assert reponse.status_code == 200
    db_session.refresh(inactif)
    assert inactif.derniere_activite is not None
    assert maintenant_utc() - inactif.derniere_activite < timedelta(minutes=1)


def _relance_envoyee(db_session, emails):
    _client(db_session, inscrit_il_y_a=5)
    service.envoyer_relances_inactivite(db_session)
    return db_session.query(RelanceInactivite).one()


def test_questionnaire_sans_connexion(client, db_session, emails):
    relance = _relance_envoyee(db_session, emails)

    infos = client.post("/api/v1/retours-inactivite/questionnaire", json={"token": relance.token})
    assert infos.status_code == 200
    corps = infos.json()
    assert corps["prenom"] == "Awa"
    assert corps["profil"] == "JAMAIS_COMMENCE"
    assert corps["nb_operations"] == 0
    assert corps["deja_repondu"] is False

    reponse = client.post(
        "/api/v1/retours-inactivite/reponse",
        json={"token": relance.token, "raisons": ["PAS_SU_COMMENCER", "PAS_SU_COMMENCER", "FONCTIONS_PAYANTES"], "commentaire": "  Trop compliqué  "},
    )
    assert reponse.status_code == 204
    db_session.refresh(relance)
    assert relance.raisons == "PAS_SU_COMMENCER,FONCTIONS_PAYANTES"
    assert relance.commentaire == "Trop compliqué"

    deuxieme = client.post("/api/v1/retours-inactivite/reponse", json={"token": relance.token, "raisons": ["AUTRE"]})
    assert deuxieme.status_code == 409


def test_le_jeton_du_questionnaire_n_ouvre_pas_le_compte(client, db_session, emails):
    relance = _relance_envoyee(db_session, emails)
    reponse = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {relance.token}"})
    assert reponse.status_code == 401


def test_lien_invalide_ou_expire(client, db_session, emails):
    assert client.post("/api/v1/retours-inactivite/questionnaire", json={"token": "x" * 43}).status_code == 404

    relance = _relance_envoyee(db_session, emails)
    relance.date_envoi -= timedelta(days=61)
    db_session.commit()
    assert client.post("/api/v1/retours-inactivite/questionnaire", json={"token": relance.token}).status_code == 404


def test_reponse_refuse_raison_inconnue_et_html(client, db_session, emails):
    relance = _relance_envoyee(db_session, emails)
    url = "/api/v1/retours-inactivite/reponse"
    assert client.post(url, json={"token": relance.token, "raisons": ["NIMPORTE"]}).status_code == 422
    assert client.post(url, json={"token": relance.token, "raisons": []}).status_code == 422
    assert client.post(url, json={"token": relance.token, "raisons": ["AUTRE"], "commentaire": "<script>"}).status_code == 422


def test_desinscription_stoppe_les_relances(client, db_session, emails):
    relance = _relance_envoyee(db_session, emails)
    assert client.post("/api/v1/retours-inactivite/desinscription", json={"token": relance.token}).status_code == 204
    db_session.refresh(relance.client)
    assert relance.client.relances_desactivees is True

    relance.client.date_creation -= timedelta(days=30)
    db_session.commit()
    _vieillir_relances(db_session, relance.client, 30)
    assert service.envoyer_relances_inactivite(db_session) == 0


def test_admin_voit_les_retours_et_les_statistiques(client, db_session, emails):
    relance = _relance_envoyee(db_session, emails)
    client.post(
        "/api/v1/retours-inactivite/reponse",
        json={"token": relance.token, "raisons": ["CONFIANCE"], "commentaire": "Peur pour mes données"},
    )
    admin = Administrateur(
        username="retours", email="retours@mynkap.cm",
        mot_de_passe=get_password_hash("adminpassword123"), niveau_acces=1, est_actif=True,
    )
    db_session.add(admin)
    db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(subject=admin.id_administrateur)}"}

    corps = client.get("/api/v1/admin/retours-inactivite", headers=headers).json()
    assert corps["stats"]["relances_envoyees"] == 1
    assert corps["stats"]["reponses"] == 1
    jamais = next(p for p in corps["stats"]["par_profil"] if p["profil"] == "JAMAIS_COMMENCE")
    assert jamais["relances_envoyees"] == 1 and jamais["reponses"] == 1
    assert jamais["par_raison"][0] == {"raison": "CONFIANCE", "nombre": 1}
    assert corps["items"][0]["profil"] == "JAMAIS_COMMENCE"
    assert corps["items"][0]["commentaire"] == "Peur pour mes données"
    assert corps["items"][0]["email_client"] == "inactif@example.com"

    # Réservé aux administrateurs.
    inactif_token = create_access_token(subject=relance.id_client)
    assert client.get("/api/v1/admin/retours-inactivite", headers={"Authorization": f"Bearer {inactif_token}"}).status_code == 403


# --- Questions personnalisées selon l'usage ---

def _operations(db, client, nombre, recurrentes=0, il_y_a=5):
    saisie = maintenant_utc() - timedelta(days=il_y_a)
    for i in range(nombre + recurrentes):
        db.add(Transaction(
            id_client=client.id_client, id_compte=1, montant=1000, type="DEPENSE",
            date=saisie.date(), est_recurrente=i >= nombre, date_creation=saisie,
        ))
    db.commit()


@pytest.mark.parametrize(
    "nombre, recurrentes, profil, raison_typique, extrait_email",
    [
        (0, 0, "JAMAIS_COMMENCE", "PAS_SU_COMMENCER", "aucune opération"),
        # Les occurrences automatiques d'une récurrence ne comptent pas.
        (0, 5, "JAMAIS_COMMENCE", "JUSTE_CURIEUX", "aucune opération"),
        (3, 0, "ARRETE_TOT", "TROP_DE_SAISIE", "3 opérations"),
        (25, 0, "ARRETE_APRES_USAGE", "BESOIN_COUVERT", "25 opérations"),
    ],
)
def test_questions_et_email_selon_l_usage(db_session, emails, nombre, recurrentes, profil, raison_typique, extrait_email):
    client = _client(db_session, inscrit_il_y_a=40, actif_il_y_a=5)
    _operations(db_session, client, nombre, recurrentes)
    service.envoyer_relances_inactivite(db_session)

    relance = db_session.query(RelanceInactivite).one()
    assert relance.profil == profil
    proposees = relance.raisons_proposees.split(",")
    assert raison_typique in proposees
    assert proposees[-1] == "AUTRE"
    assert extrait_email in emails[0][2]


def test_profils_differents_questions_differentes():
    jamais = set(service.raisons_pour("JAMAIS_COMMENCE", False))
    arrete = set(service.raisons_pour("ARRETE_APRES_USAGE", False))
    assert "PAS_SU_COMMENCER" in jamais and "PAS_SU_COMMENCER" not in arrete
    assert "PAUSE" in arrete and "PAUSE" not in jamais


def test_question_prix_selon_le_plan(db_session, emails):
    gratuit = _client(db_session, "gratuit@example.com", inscrit_il_y_a=10)
    payant = _client(db_session, "payant@example.com", inscrit_il_y_a=10)
    premium = db_session.query(Plan).filter_by(nom="PREMIUM").one()
    db_session.add(Abonnement(id_client=payant.id_client, id_plan=premium.id_plan, statut="ACTIF"))
    db_session.commit()
    service.envoyer_relances_inactivite(db_session)

    def proposees(c):
        return db_session.query(RelanceInactivite).filter_by(id_client=c.id_client).one().raisons_proposees.split(",")

    assert "FONCTIONS_PAYANTES" in proposees(gratuit) and "ABONNEMENT_TROP_CHER" not in proposees(gratuit)
    assert "ABONNEMENT_TROP_CHER" in proposees(payant) and "FONCTIONS_PAYANTES" not in proposees(payant)


def test_reponse_refuse_une_raison_d_un_autre_profil(client, db_session, emails):
    relance = _relance_envoyee(db_session, emails)  # JAMAIS_COMMENCE
    reponse = client.post(
        "/api/v1/retours-inactivite/reponse",
        json={"token": relance.token, "raisons": ["PAUSE"]},
    )
    assert reponse.status_code == 422


def test_echec_d_envoi_ne_consomme_pas_la_relance(db_session, monkeypatch):
    _client(db_session, inscrit_il_y_a=5)
    monkeypatch.setattr(service, "_envoyer_email", lambda *a: False)
    assert service.envoyer_relances_inactivite(db_session) == 0
    assert db_session.query(RelanceInactivite).count() == 0

    # Le lendemain, le fournisseur répond : la relance 1 part bien.
    monkeypatch.setattr(service, "_envoyer_email", lambda *a: True)
    assert service.envoyer_relances_inactivite(db_session) == 1


def test_email_echappe_le_prenom(db_session, emails):
    _client(db_session, inscrit_il_y_a=5, first_name="<b>Awa</b>")
    service.envoyer_relances_inactivite(db_session)
    contenu = emails[0][2]
    assert "<b>Awa</b>" not in contenu
    assert "&lt;b&gt;Awa&lt;/b&gt;" in contenu
    assert "https://my-nkap.com/logo-mynkap.png" in contenu


# --- Mise en page des e-mails d'authentification ---

def test_email_code_verification_affiche_le_code_et_echappe_le_prenom():
    from app.core.emails import email_code_verification
    contenu = email_code_verification("042917", "<i>Awa</i>", 45)
    assert "042917" in contenu
    assert "Valable 45 minutes" in contenu
    assert "<i>Awa</i>" not in contenu and "&lt;i&gt;Awa&lt;/i&gt;" in contenu
    assert "https://my-nkap.com/logo-mynkap.png" in contenu


def test_email_reinitialisation_contient_le_lien():
    from app.core.emails import email_reinitialisation
    contenu = email_reinitialisation("https://my-nkap.com/reset-password?token=abc", "Awa", 15)
    assert 'href="https://my-nkap.com/reset-password?token=abc"' in contenu
    assert "15 minutes" in contenu


# --- Une seule relance, plusieurs canaux ---

def test_relance_aussi_dans_l_application(db_session, emails):
    from app.modules.notifications.models import Notification
    client = _client(db_session, inscrit_il_y_a=5)
    service.envoyer_relances_inactivite(db_session)
    relance = db_session.query(RelanceInactivite).one()
    assert relance.canaux == "email,app"
    notification = db_session.query(Notification).filter_by(id_utilisateur=client.id_client).one()
    assert notification.type == "RELANCE_INACTIVITE"
    assert notification.lien == f"/retour?token={relance.token}"


def test_push_seul_suffit_si_l_email_echoue(db_session, monkeypatch):
    _client(db_session, inscrit_il_y_a=5)
    monkeypatch.setattr(service, "_envoyer_email", lambda *a: False)
    monkeypatch.setattr(service, "_envoyer_push", lambda *a: 1)
    assert service.envoyer_relances_inactivite(db_session) == 1
    assert db_session.query(RelanceInactivite).one().canaux == "push,app"


def test_reponse_sur_mobile_clot_la_relance_partout(client, db_session, emails):
    from app.modules.notifications.models import Notification
    relance = _relance_envoyee(db_session, emails)
    reponse = client.post(
        "/api/v1/retours-inactivite/reponse",
        json={"token": relance.token, "raisons": ["PAS_LE_TEMPS"], "canal": "mobile"},
    )
    assert reponse.status_code == 204
    db_session.refresh(relance)
    assert relance.canal_reponse == "mobile"
    notification = db_session.query(Notification).filter_by(lien=f"/retour?token={relance.token}").one()
    db_session.refresh(notification)
    assert notification.est_lue is True

    # Le web voit que c'est déjà fait.
    infos = client.post("/api/v1/retours-inactivite/questionnaire", json={"token": relance.token}).json()
    assert infos["deja_repondu"] is True
    assert client.post(
        "/api/v1/retours-inactivite/reponse", json={"token": relance.token, "raisons": ["AUTRE"], "canal": "web"},
    ).status_code == 409
