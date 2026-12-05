from datetime import timedelta

import pytest

from app.core.security import get_password_hash
from app.core.time import maintenant_utc
from app.modules.astuces import encouragements
from app.modules.astuces.models import EncouragementEnvoye
from app.modules.auth.models import Client
from app.modules.notifications.models import Notification
from app.modules.transactions.models import Transaction


def _client(db, email="regulier@example.com", **champs):
    champs = {"est_actif": True, "email_verifie": True, **champs}
    client = Client(
        email=email, mot_de_passe=get_password_hash("motdepasse123"), first_name="Awa", last_name="B",
        phone="+237600000000", date_creation=maintenant_utc() - timedelta(days=60), **champs,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def _saisies(db, client, jours, par_jour=1, recurrente=False):
    """Une ou plusieurs opérations saisies il y a 0, 1, … jours (une liste de décalages)."""
    for decalage in jours:
        moment = maintenant_utc() - timedelta(days=decalage, hours=1)
        for _ in range(par_jour):
            db.add(Transaction(
                id_client=client.id_client, id_compte=1, montant=1500, type="DEPENSE",
                date=moment.date(), date_creation=moment, est_recurrente=recurrente,
            ))
    db.commit()


def _notifications(db, client):
    return db.query(Notification).filter_by(id_utilisateur=client.id_client, type="ENCOURAGEMENT").all()


def test_client_regulier_encourage_avec_ses_chiffres(db_session):
    awa = _client(db_session)
    _saisies(db_session, awa, [0, 1, 3, 5], par_jour=2)
    assert encouragements.envoyer_encouragements_hebdomadaires(db_session) == 1

    notification = _notifications(db_session, awa)[0]
    assert notification.titre == "Belle régularité cette semaine"
    assert "4 jours sur 7" in notification.message and "8 opérations" in notification.message
    assert "Continuez ainsi" in notification.message
    assert notification.lien == "/transactions"


def test_moins_de_4_jours_pas_d_encouragement(db_session):
    awa = _client(db_session)
    _saisies(db_session, awa, [0, 1, 2], par_jour=5)
    assert encouragements.envoyer_encouragements_hebdomadaires(db_session) == 0


def test_recurrences_automatiques_ne_comptent_pas(db_session):
    awa = _client(db_session)
    _saisies(db_session, awa, [0, 1, 2, 3, 4], recurrente=True)
    assert encouragements.envoyer_encouragements_hebdomadaires(db_session) == 0


def test_saisies_de_plus_de_7_jours_ne_comptent_pas(db_session):
    awa = _client(db_session)
    _saisies(db_session, awa, [8, 9, 10, 11])
    assert encouragements.envoyer_encouragements_hebdomadaires(db_session) == 0


def _vieillir(db, client, jours):
    for envoi in db.query(EncouragementEnvoye).filter_by(id_client=client.id_client):
        envoi.date_envoi -= timedelta(days=jours)
    db.commit()


def test_la_serie_grandit_semaine_apres_semaine(db_session):
    awa = _client(db_session)
    _saisies(db_session, awa, [0, 1, 2, 3])
    titres = []
    for _ in range(4):
        encouragements.envoyer_encouragements_hebdomadaires(db_session)
        _vieillir(db_session, awa, 7)
    titres = [n.titre for n in sorted(_notifications(db_session, awa), key=lambda n: n.id_notification)]
    assert titres == ["Belle régularité cette semaine", "2 semaines de suite", "3 semaines de suite", "Un mois de suivi régulier"]
    assert "très discipliné(e)" in sorted(_notifications(db_session, awa), key=lambda n: n.id_notification)[1].message


def test_une_semaine_sans_regularite_remet_la_serie_a_zero(db_session):
    awa = _client(db_session)
    _saisies(db_session, awa, [0, 1, 2, 3])
    encouragements.envoyer_encouragements_hebdomadaires(db_session)
    _vieillir(db_session, awa, 14)  # une semaine sautée
    encouragements.envoyer_encouragements_hebdomadaires(db_session)
    series = [e.serie for e in db_session.query(EncouragementEnvoye).order_by(EncouragementEnvoye.id_encouragement)]
    assert series == [1, 1]


@pytest.mark.parametrize(
    "champs",
    [{"astuces_desactivees": True}, {"est_actif": False}, {"statut_compte": "SUSPENDU"}, {"email_verifie": False}],
)
def test_clients_exclus(db_session, champs):
    awa = _client(db_session, **champs)
    _saisies(db_session, awa, [0, 1, 2, 3, 4])
    assert encouragements.envoyer_encouragements_hebdomadaires(db_session) == 0
