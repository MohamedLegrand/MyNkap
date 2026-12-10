"""Vœux de Noël et de Nouvel An (voir astuces.fetes)."""
from datetime import date
from decimal import Decimal

import pytest

from app.core.security import get_password_hash
from app.modules.astuces import fetes
from app.modules.auth.models import Client
from app.modules.comptes.models import CompteFinancier
from app.modules.notifications.models import Notification
from app.modules.transactions.models import Transaction


@pytest.fixture()
def emails(monkeypatch):
    envoyes = []
    monkeypatch.setattr(fetes, "_envoyer_email", lambda dest, sujet, html: envoyes.append((dest, sujet, html)) or True)
    return envoyes


def _client(db, email, **champs):
    client = Client(email=email, mot_de_passe=get_password_hash("x12345678"), first_name="Awa", last_name="B",
                    phone="+237690000000", est_actif=True, email_verifie=True, **champs)
    db.add(client)
    db.commit()
    return client


def test_noel_une_fois_par_client_avec_ses_depenses_de_decembre(db_session, emails):
    awa = _client(db_session, "awa@test.cm")
    _client(db_session, "sans-astuces@test.cm", astuces_desactivees=True)
    compte = CompteFinancier(id_client=awa.id_client, nom="MoMo", type="MOBILE_MONEY", solde=0)
    db_session.add(compte)
    db_session.commit()
    db_session.add(Transaction(id_client=awa.id_client, id_compte=compte.id_compte, montant=Decimal("87500"),
                               type="DEPENSE", date=date(2026, 12, 20)))
    db_session.add(Transaction(id_client=awa.id_client, id_compte=compte.id_compte, montant=Decimal("10000"),
                               type="DEPENSE", date=date(2026, 11, 28)))
    db_session.commit()

    assert fetes.envoyer_voeux_noel(db_session, date(2026, 12, 25)) == 1
    (dest, sujet, html), = emails
    assert dest == "awa@test.cm" and sujet == "Joyeux Noël, Awa"
    assert "87 500 FCFA" in html and "naissance de Jésus" in html
    notif = db_session.query(Notification).filter_by(id_utilisateur=awa.id_client, type="FETE").one()
    assert notif.titre == "Joyeux Noël"

    # Tâche relancée : rien n'est renvoyé.
    assert fetes.envoyer_voeux_noel(db_session, date(2026, 12, 25)) == 0
    assert len(emails) == 1


def test_nouvel_an_compte_les_operations_de_l_annee_passee(db_session, emails):
    awa = _client(db_session, "awa@test.cm")
    compte = CompteFinancier(id_client=awa.id_client, nom="MoMo", type="MOBILE_MONEY", solde=0)
    db_session.add(compte)
    db_session.commit()
    for jour in (3, 4, 5):
        db_session.add(Transaction(id_client=awa.id_client, id_compte=compte.id_compte, montant=Decimal("1000"),
                                   type="DEPENSE", date=date(2026, 6, jour)))
    db_session.commit()

    assert fetes.envoyer_voeux_nouvel_an(db_session, date(2027, 1, 1)) == 1
    (_, sujet, html), = emails
    assert sujet == "Bonne année 2027, Awa"
    assert "Vos opérations notées dans MyNkap en 2026" in html and ">3<" in html
    assert "/guide/intelligence-financiere" in html


def test_sans_historique_pas_de_chiffre_vide():
    html = fetes.message_noel("", 2026, Decimal("0")).html
    assert "Vos dépenses notées" not in html and "Joyeux Noël de la part de MyNkap" in html
    html = fetes.message_nouvel_an("", 2027, 0).html
    assert "Vos opérations notées" not in html


def test_minuit_a_douala_est_deja_le_nouveau_jour(monkeypatch):
    """La tâche tourne le 31 décembre à 23h UTC : à Douala, c'est le 1er janvier."""
    from datetime import datetime, timezone

    class Horloge(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 31, 23, 0, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(fetes, "datetime", Horloge)
    assert fetes.aujourdhui_douala() == date(2027, 1, 1)
