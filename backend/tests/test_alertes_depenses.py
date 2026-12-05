"""
Alertes de dépenses quotidiennes (voir alertes.service) : dérapage d'une
catégorie par rapport aux mêmes dates des mois précédents, compte qui va
tomber à zéro avant la fin du mois, e-mail au plus une fois par semaine.
La date du jour est injectée : 20/06/2026.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app.core.security import create_access_token, get_password_hash
from app.modules.alertes import service
from app.modules.alertes.models import AlerteDepenseEnvoyee
from app.modules.auth.models import Client
from app.modules.budgets.models import Categorie
from app.modules.comptes.models import CompteFinancier
from app.modules.notifications.models import Notification
from app.modules.transactions.models import Transaction

# Capturée à l'import, avant le mock autouse de conftest.
VRAIE_REDACTION = service.rediger_avec_ia

REF = date(2026, 6, 20)
MAINTENANT = datetime(2026, 6, 20, 7, 0)


@pytest.fixture()
def emails(monkeypatch):
    envoyes = []
    monkeypatch.setattr(service, "_envoyer_email", lambda dest, sujet, html: envoyes.append((dest, sujet, html)) or True)
    return envoyes


def _client(db, email="awa@example.com", **champs):
    client = Client(
        email=email, mot_de_passe=get_password_hash("motdepasse123"), first_name="Awa", last_name="B",
        phone="+237600000000", est_actif=True, email_verifie=True, **champs,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def _compte(db, client, solde):
    compte = CompteFinancier(id_client=client.id_client, nom="Orange Money", type="MOBILE_MONEY", solde=solde)
    db.add(compte)
    db.commit()
    return compte


def _categorie(db, client, nom):
    categorie = Categorie(id_client=client.id_client, nom=nom, type="DEPENSE")
    db.add(categorie)
    db.commit()
    return categorie


def _depense(db, client, compte, categorie, montant, jour):
    db.add(Transaction(
        id_client=client.id_client, id_compte=compte.id_compte, id_categorie=categorie.id_categorie,
        montant=Decimal(montant), type="DEPENSE", date=jour,
    ))
    db.commit()


def _habitude_transport(db, client, compte, transport, ce_mois):
    """20 000 FCFA de transport du 1er au 20 des trois mois précédents,
    `ce_mois` FCFA du 1er au 20 juin."""
    for mois in (3, 4, 5):
        _depense(db, client, compte, transport, 20000, date(2026, mois, 10))
        _depense(db, client, compte, transport, 30000, date(2026, mois, 25))  # après le 20 : hors comparaison
    _depense(db, client, compte, transport, ce_mois, date(2026, 6, 12))


def test_derapage_detecte_aux_memes_dates(db_session):
    awa = _client(db_session)
    compte = _compte(db_session, awa, 10_000_000)
    transport = _categorie(db_session, awa, "Transport")
    _habitude_transport(db_session, awa, compte, transport, 45000)

    derapages = service.detecter_derapages(db_session, awa.id_client, REF)
    assert [(d.categorie, d.actuel, d.habituel) for d in derapages] == [("Transport", Decimal("45000"), Decimal("20000"))]


def test_pas_de_derapage_sous_les_seuils_ou_sans_historique(db_session):
    awa = _client(db_session)
    compte = _compte(db_session, awa, 10_000_000)
    transport = _categorie(db_session, awa, "Transport")
    _habitude_transport(db_session, awa, compte, transport, 28000)  # +40 % : sous le seuil de 50 %
    assert service.detecter_derapages(db_session, awa.id_client, REF) == []

    eric = _client(db_session, email="eric@example.com")
    compte_eric = _compte(db_session, eric, 10_000_000)
    taxi = _categorie(db_session, eric, "Transport")
    _depense(db_session, eric, compte_eric, taxi, 5000, date(2026, 5, 10))  # un seul mois d'historique
    _depense(db_session, eric, compte_eric, taxi, 90000, date(2026, 6, 12))
    assert service.detecter_derapages(db_session, eric.id_client, REF) == []

    # Trop tôt dans le mois pour comparer
    assert service.detecter_derapages(db_session, awa.id_client, date(2026, 6, 5)) == []


def test_alerte_complete_notification_email_et_anti_repetition(db_session, emails):
    awa = _client(db_session)
    compte = _compte(db_session, awa, 10_000_000)
    transport = _categorie(db_session, awa, "Transport")
    _habitude_transport(db_session, awa, compte, transport, 45000)

    assert service.envoyer_alertes_depenses(db_session, REF, MAINTENANT) == 1

    notif = db_session.query(Notification).filter_by(id_utilisateur=awa.id_client, type="ALERTE_DEPENSE").one()
    assert notif.titre == "Dépenses « Transport » : plus du double de d'habitude"
    assert service.montant(45000) in notif.message and service.montant(20000) in notif.message
    assert notif.lien == "/dashboard?tab=analyse"

    (dest, sujet, html), = emails
    assert dest == "awa@example.com"
    assert "Transport" in sujet
    assert service.montant(45000) in html and "Désactiver ces alertes" in html and "tab=settings" in html

    # Le lendemain : même dérapage, déjà signalé ce mois-ci -> rien.
    assert service.envoyer_alertes_depenses(db_session, REF + timedelta(days=1), MAINTENANT + timedelta(days=1)) == 0
    assert len(emails) == 1


def test_rupture_de_solde_envoyee_par_email_avec_la_date(db_session, emails):
    awa = _client(db_session)
    compte = _compte(db_session, awa, 15000)
    courses = _categorie(db_session, awa, "Alimentation")
    for jour in range(1, 20):
        _depense(db_session, awa, compte, courses, 3000, date(2026, 6, jour))  # 57 000 sur 30 j = 1 900 / jour

    assert service.envoyer_alertes_depenses(db_session, REF, MAINTENANT) == 1
    (_, sujet, html), = emails
    # 15 000 FCFA à 1 900 FCFA par jour : 7 jours pleins, donc vers le 27 juin.
    assert "vers le 27 juin" in sujet
    assert "Orange Money" in html
    alerte = db_session.query(AlerteDepenseEnvoyee).filter_by(id_client=awa.id_client, type="RUPTURE").one()
    assert alerte.par_email is True


def test_un_email_par_semaine_au_plus(db_session, emails):
    awa = _client(db_session)
    compte = _compte(db_session, awa, 10_000_000)
    transport = _categorie(db_session, awa, "Transport")
    loisirs = _categorie(db_session, awa, "Loisirs")
    _habitude_transport(db_session, awa, compte, transport, 45000)
    service.envoyer_alertes_depenses(db_session, REF, MAINTENANT)

    # 3 jours plus tard, un nouveau dérapage : notification oui, e-mail non.
    for mois in (3, 4, 5):
        _depense(db_session, awa, compte, loisirs, 15000, date(2026, mois, 5))
    _depense(db_session, awa, compte, loisirs, 60000, date(2026, 6, 22))
    assert service.envoyer_alertes_depenses(db_session, date(2026, 6, 23), MAINTENANT + timedelta(days=3)) == 1
    assert len(emails) == 1
    assert db_session.query(Notification).filter_by(id_utilisateur=awa.id_client, type="ALERTE_DEPENSE").count() == 2


def test_client_qui_a_coupe_les_alertes_ne_recoit_rien(db_session, emails, client):
    awa = _client(db_session)
    compte = _compte(db_session, awa, 10_000_000)
    transport = _categorie(db_session, awa, "Transport")
    _habitude_transport(db_session, awa, compte, transport, 45000)

    headers = {"Authorization": f"Bearer {create_access_token(subject=awa.id_client)}"}
    assert client.get("/api/v1/alertes-depenses/preference", headers=headers).json() == {"actives": True}
    res = client.put("/api/v1/alertes-depenses/preference", json={"actives": False}, headers=headers)
    assert res.json() == {"actives": False}

    assert service.envoyer_alertes_depenses(db_session, REF, MAINTENANT) == 0
    assert emails == []


def test_texte_de_l_ia_utilise_s_il_ne_cite_que_les_chiffres_fournis(db_session, emails, monkeypatch):
    from app.modules.jarvis import service as jarvis_service

    faits = ["Catégorie « Transport » : 45 000 FCFA depuis le 1er juin, contre 20 000 FCFA en moyenne."]
    monkeypatch.setattr(service.settings, "GROQ_API_KEY", "cle-de-test")
    vraie = VRAIE_REDACTION

    bonne = {"sujet": "Transport : 45 000 FCFA ce mois-ci", "titre": "Vos dépenses de transport",
             "paragraphe": "Awa, vos trajets coûtent 45 000 FCFA depuis le 1er juin, contre 20 000 FCFA d'habitude."}
    monkeypatch.setattr(jarvis_service, "_appeler_groq", lambda *a: bonne)
    assert vraie("Awa", faits) == bonne

    inventee = {**bonne, "paragraphe": "Réduisez de 15 000 FCFA par semaine."}
    monkeypatch.setattr(jarvis_service, "_appeler_groq", lambda *a: inventee)
    assert vraie("Awa", faits) is None

    def panne(*a):
        raise jarvis_service.ServiceIAIndisponibleError("timeout")
    monkeypatch.setattr(jarvis_service, "_appeler_groq", panne)
    assert vraie("Awa", faits) is None
