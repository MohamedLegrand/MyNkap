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
        "est_operation": True, "nature": "DEPENSE", "montant": 500, "frais": 0,
        "description": "Forfait internet Mobile Surf 500", "categorie": categorie,
        "icone": "wifi", "source_type": "MOBILE_MONEY", "fournisseur": "Orange Money",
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
        "est_operation": True, "nature": "REVENU", "montant": 15000, "frais": 0,
        "description": "Transfert reçu de Paul", "categorie": "Transferts reçus", "icone": "arrow-left-right",
        "source_type": "MOBILE_MONEY", "fournisseur": "MTN Mobile Money",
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


def _compte(db_session, session, nom, type_, solde=0, logo=None):
    compte = CompteFinancier(
        id_client=session["client"].id_client, nom=nom, type=type_, solde=Decimal(solde), logo=logo,
    )
    db_session.add(compte)
    db_session.commit()
    return compte


def test_paiement_par_carte_va_sur_le_compte_bancaire(client, db_session, session, ia):
    banque = _compte(db_session, session, "Afriland", "BANCAIRE", 200000)
    ia["reponse"] = {
        "est_operation": True, "nature": "DEPENSE", "montant": 12500, "frais": 0,
        "description": "Paiement carte Supermarché Mahima", "categorie": "Alimentation", "icone": "shopping-bag",
        "source_type": "BANCAIRE", "fournisseur": "Afriland First Bank",
    }
    (resultat,) = _envoyer(
        client, session, expediteur="AFRILAND", corps="Paiement CB 12 500 XAF chez MAHIMA le 20/12. Solde dispo 187 500 XAF",
    ).json()
    assert resultat["statut"] == "AJOUTEE" and resultat["compte"] == "Afriland"
    assert resultat["categorie"] == "Alimentation" and resultat["categorie_creee"] is False
    db_session.refresh(banque)
    assert banque.solde == Decimal(187500)


def test_wave_reconnu_par_le_logo_du_compte(client, db_session, session, ia):
    wave = _compte(db_session, session, "Mon portefeuille", "MOBILE_MONEY", 5000, logo="/mobile-money/wave.jpg")
    ia["reponse"] = {
        "est_operation": True, "nature": "DEPENSE", "montant": 2000, "frais": 0,
        "description": "Paiement Wave", "categorie": "Restaurant", "icone": "utensils",
        "source_type": "MOBILE_MONEY", "fournisseur": "Wave",
    }
    (resultat,) = _envoyer(client, session, expediteur="Wave", corps="Vous avez paye 2000F a CHEZ TANTI.").json()
    assert resultat["statut"] == "AJOUTEE" and resultat["compte"] == "Mon portefeuille"
    assert resultat["categorie_creee"] is True
    db_session.refresh(wave)
    assert wave.solde == Decimal(3000)


def test_retrait_chez_un_agent_devient_un_virement_vers_les_especes(client, db_session, session, ia):
    especes = _compte(db_session, session, "Espèces", "ESPECES", 0)
    ia["reponse"] = {
        "est_operation": True, "nature": "RETRAIT_ESPECES", "montant": 5000, "frais": 100,
        "description": "Retrait chez un agent", "categorie": "Retrait d'espèces", "icone": "wallet",
        "source_type": "MOBILE_MONEY", "fournisseur": "Orange Money",
    }
    (resultat,) = _envoyer(
        client, session, corps="Retrait de 5000 FCFA effectue. Frais: 100 FCFA. Nouveau solde: 4900 FCFA.",
    ).json()
    assert resultat["statut"] == "AJOUTEE" and resultat["type"] == "VIREMENT" and resultat["frais"] == 100
    db_session.refresh(especes)
    db_session.refresh(session["compte"])
    assert especes.solde == Decimal(5000)
    assert session["compte"].solde == Decimal(4900)
    frais = db_session.query(Transaction).filter(Transaction.type == "DEPENSE").one()
    assert frais.montant == Decimal(100) and frais.categorie.nom == "Frais de transaction"
    # Pas une dépense : aucune catégorie « Retrait d'espèces » n'est créée.
    assert db_session.query(Categorie).filter(Categorie.nom == "Retrait d'espèces").count() == 0


def test_retrait_sans_compte_especes_cree_le_compte(client, db_session, session, ia):
    ia["reponse"] = {
        "est_operation": True, "nature": "RETRAIT_ESPECES", "montant": 500, "frais": 0,
        "description": "Retrait chez un agent", "categorie": "Retrait d'espèces", "icone": "wallet",
        "source_type": "MOBILE_MONEY", "fournisseur": "MTN MoMo",
    }
    session["compte"].nom = "MTN MoMo"
    db_session.commit()
    (resultat,) = _envoyer(client, session, expediteur="MobileMoney", corps="Retrait de 500 FCFA effectue.").json()
    assert resultat["statut"] == "AJOUTEE" and resultat["type"] == "VIREMENT"
    assert resultat["vers"] == "Espèces" and resultat["compte_especes_cree"] is True

    especes = db_session.query(CompteFinancier).filter(CompteFinancier.type == "ESPECES").one()
    assert especes.solde == Decimal(500)
    db_session.refresh(session["compte"])
    assert session["compte"].solde == Decimal(9500)
    assert db_session.query(Transaction).filter(Transaction.type == "DEPENSE").count() == 0
    notification = db_session.query(Notification).filter(Notification.type == "SMS_IMPORT").one()
    assert "a été créé" in notification.message


def test_retrait_solde_insuffisant_ne_cree_pas_de_compte_especes(client, db_session, session, ia):
    session["compte"].solde = Decimal(100)
    db_session.commit()
    ia["reponse"] = {
        "est_operation": True, "nature": "RETRAIT_ESPECES", "montant": 500, "frais": 0,
        "description": "Retrait", "categorie": "Retrait", "icone": "wallet",
        "source_type": "MOBILE_MONEY", "fournisseur": "Orange Money",
    }
    (resultat,) = _envoyer(client, session, corps="Retrait de 500 FCFA effectue.").json()
    assert resultat["statut"] == "SOLDE_INSUFFISANT"
    assert db_session.query(CompteFinancier).filter(CompteFinancier.type == "ESPECES").count() == 0


def test_frais_absents_du_sms_ignores(client, db_session, session, ia):
    ia["reponse"] = {**_forfait(), "frais": 75}
    (resultat,) = _envoyer(client, session).json()
    assert resultat["statut"] == "AJOUTEE" and resultat["frais"] == 0
    assert db_session.query(Transaction).filter(Transaction.type == "DEPENSE").count() == 1


def test_aucun_compte_correspondant(client, db_session, session, ia):
    _compte(db_session, session, "MTN MoMo", "MOBILE_MONEY", 1000)
    ia["reponse"] = {
        "est_operation": True, "nature": "DEPENSE", "montant": 12500, "frais": 0,
        "description": "Paiement carte", "categorie": "Alimentation", "icone": "shopping-bag",
        "source_type": "BANCAIRE", "fournisseur": "Société Générale",
    }
    (resultat,) = _envoyer(client, session, expediteur="SGC", corps="Paiement carte 12 500 XAF.").json()
    assert resultat["statut"] == "AUCUN_COMPTE"
    notification = db_session.query(Notification).filter(Notification.type == "SMS_IMPORT").one()
    assert "ajoutez le compte" in notification.message


def test_sms_mtn_ne_debite_jamais_le_compte_orange(client, db_session, session, ia):
    ia["reponse"] = {**_forfait(), "fournisseur": "MTN MoMo"}
    (resultat,) = _envoyer(client, session, expediteur="MTN", corps="Forfait 500 Mo active. Prix 500 FCFA.").json()
    assert resultat["statut"] == "AUCUN_COMPTE"


def test_seul_compte_mobile_money_au_nom_neutre_utilise(client, db_session, session, ia):
    session["compte"].nom = "Mon téléphone"
    db_session.commit()
    ia["reponse"] = {**_forfait(), "fournisseur": "MTN MoMo"}
    (resultat,) = _envoyer(client, session, expediteur="MTN", corps="Forfait 500 Mo active. Prix 500 FCFA.").json()
    assert resultat["statut"] == "AJOUTEE" and resultat["compte"] == "Mon téléphone"
