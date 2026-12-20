"""
Import automatique des SMS d'opérateur (voir sms.service). L'IA est
remplacée par une réponse fixe : on teste ce que le serveur fait de sa
réponse (catégorie trouvée ou créée, garde-fous, doublons).
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.modules.auth.models import Client
from app.modules.budgets.models import Categorie
from app.modules.comptes.models import CompteFinancier
from app.modules.notifications.models import Notification
from app.modules.sms import service
from app.modules.sms.models import SmsImporte
from app.modules.transactions.models import Transaction
from tests.conftest import se_connecter

SMS_SURF = "Votre forfait Mobile Surf 500 a ete active avec succes. Valable 24h."


@pytest.fixture()
def ia(monkeypatch):
    """Réponse de l'IA à renvoyer, modifiable par chaque test ; les appels
    sont comptés."""
    etat = {"reponse": None, "appels": 0}

    def fausse_ia(expediteur, corps, categories):
        etat["appels"] += 1
        etat["categories_vues"] = [c.nom for c in categories]
        return etat["reponse"]

    monkeypatch.setattr(service, "analyser_avec_ia", fausse_ia)
    return etat


@pytest.fixture()
def session(client, db_session):
    """Client connecté avec un compte Orange Money de 10 000 FCFA."""
    client.post("/api/v1/auth/register", json={
        "email": "awa@test.cm", "mot_de_passe": "motdepasse123", "first_name": "Awa",
        "last_name": "B", "phone": "+237690000000",
    })
    jeton = se_connecter(client, "awa@test.cm", "motdepasse123").json()["access_token"]
    awa = db_session.query(Client).filter(Client.email == "awa@test.cm").one()
    compte = CompteFinancier(id_client=awa.id_client, nom="Orange Money", type="MOBILE_MONEY", solde=Decimal(10000))
    db_session.add(compte)
    db_session.commit()
    return {"headers": {"Authorization": f"Bearer {jeton}"}, "client": awa, "compte": compte}


def _envoyer(client, session, corps=SMS_SURF, expediteur="OrangeCM", date=None):
    date = date or datetime.now(timezone.utc) - timedelta(minutes=5)
    return client.post(
        "/api/v1/sms/importer",
        json={"messages": [{"expediteur": expediteur, "corps": corps, "date_reception": date.isoformat()}]},
        headers=session["headers"],
    )


def _forfait(categorie="Connexion internet"):
    return {
        "est_operation": True, "type": "DEPENSE", "montant": 500,
        "description": "Forfait internet Mobile Surf 500", "categorie": categorie,
        "icone": "wifi", "operateur": "ORANGE",
    }


def test_forfait_internet_cree_la_categorie_et_la_depense(client, db_session, session, ia):
    ia["reponse"] = _forfait()
    res = _envoyer(client, session)
    assert res.status_code == 200
    (resultat,) = res.json()
    assert resultat["statut"] == "AJOUTEE" and resultat["categorie_creee"] is True

    categorie = db_session.query(Categorie).filter(Categorie.nom == "Connexion internet").one()
    assert categorie.type == "DEPENSE" and categorie.icone == "wifi"
    transaction = db_session.query(Transaction).filter(Transaction.type == "DEPENSE").one()
    assert transaction.montant == Decimal(500) and transaction.id_categorie == categorie.id_categorie
    db_session.refresh(session["compte"])
    assert session["compte"].solde == Decimal(9500)

    notification = db_session.query(Notification).filter(Notification.type == "SMS_IMPORT").one()
    assert "500 FCFA" in notification.message and "a été créée" in notification.message


def test_categorie_existante_reutilisee_sans_tenir_compte_des_accents(client, db_session, session, ia):
    ia["reponse"] = _forfait()
    _envoyer(client, session)
    ia["reponse"] = _forfait(categorie="connexion INTERNET")
    (resultat,) = _envoyer(client, session, corps=SMS_SURF + " Ref 2").json()
    assert resultat["statut"] == "AJOUTEE" and resultat["categorie_creee"] is False
    assert db_session.query(Categorie).filter(Categorie.nom.ilike("connexion internet")).count() == 1


def test_meme_sms_jamais_traite_deux_fois(client, db_session, session, ia):
    ia["reponse"] = _forfait()
    date = datetime.now(timezone.utc) - timedelta(hours=1)
    _envoyer(client, session, date=date)
    (resultat,) = _envoyer(client, session, date=date).json()
    assert resultat["statut"] == "DEJA_TRAITE"
    assert ia["appels"] == 1
    assert db_session.query(Transaction).filter(Transaction.type == "DEPENSE").count() == 1


def test_montant_absent_du_sms_refuse(client, db_session, session, ia):
    ia["reponse"] = {**_forfait(), "montant": 5000}
    (resultat,) = _envoyer(client, session).json()
    assert resultat["statut"] == "IGNOREE"
    assert db_session.query(Transaction).filter(Transaction.type == "DEPENSE").count() == 0


def test_publicite_ignoree(client, db_session, session, ia):
    ia["reponse"] = {"est_operation": False}
    (resultat,) = _envoyer(client, session, corps="Profitez de -50% sur Mobile Surf 1000 ce week-end !").json()
    assert resultat["statut"] == "IGNOREE"
    assert db_session.query(Notification).filter(Notification.type == "SMS_IMPORT").count() == 0


def test_code_secret_jamais_envoye_a_l_ia(client, session, ia):
    (resultat,) = _envoyer(client, session, corps="Votre code de confirmation est 482913. Ne le partagez pas.").json()
    assert resultat["statut"] == "IGNOREE" and ia["appels"] == 0


def test_ia_indisponible_le_sms_sera_retente(client, db_session, session, ia):
    ia["reponse"] = None
    date = datetime.now(timezone.utc) - timedelta(minutes=10)
    (resultat,) = _envoyer(client, session, date=date).json()
    assert resultat["statut"] == "IA_INDISPONIBLE"
    assert db_session.query(SmsImporte).count() == 0

    ia["reponse"] = _forfait()
    (resultat,) = _envoyer(client, session, date=date).json()
    assert resultat["statut"] == "AJOUTEE"


def test_solde_insuffisant_signale(client, db_session, session, ia):
    session["compte"].solde = Decimal(100)
    db_session.commit()
    ia["reponse"] = _forfait()
    (resultat,) = _envoyer(client, session).json()
    assert resultat["statut"] == "SOLDE_INSUFFISANT"
    notification = db_session.query(Notification).filter(Notification.type == "SMS_IMPORT").one()
    assert "trop bas" in notification.message


def test_transfert_recu_mtn_va_sur_le_compte_momo(client, db_session, session, ia):
    momo = CompteFinancier(id_client=session["client"].id_client, nom="MTN MoMo", type="MOBILE_MONEY", solde=0)
    db_session.add(momo)
    db_session.commit()
    ia["reponse"] = {
        "est_operation": True, "type": "REVENU", "montant": 15000, "description": "Transfert reçu de Paul",
        "categorie": "Transferts reçus", "icone": "arrow-left-right", "operateur": "MTN",
    }
    (resultat,) = _envoyer(
        client, session, expediteur="MobileMoney", corps="Vous avez recu 15 000 FCFA de PAUL. Nouveau solde : 15 000 FCFA."
    ).json()
    assert resultat["statut"] == "AJOUTEE" and resultat["compte"] == "MTN MoMo"
    assert resultat["categorie_creee"] is False  # catégorie par défaut de l'inscription
    db_session.refresh(momo)
    assert momo.solde == Decimal(15000)


def test_montants_du_texte():
    assert service.montants_du_texte("Retrait de 1 500 FCFA, frais 50F. Solde: 12.300,00 FCFA") == {1500, 50, 12300}


def test_sms_trop_ancien_ignore(client, session, ia):
    ia["reponse"] = _forfait()
    (resultat,) = _envoyer(client, session, date=datetime.now(timezone.utc) - timedelta(days=45)).json()
    assert resultat["statut"] == "IGNOREE" and ia["appels"] == 0
