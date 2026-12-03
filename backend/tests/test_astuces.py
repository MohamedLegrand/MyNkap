from datetime import timedelta

from app.core.security import create_access_token, get_password_hash
from app.core.time import maintenant_utc
from app.modules.astuces import service
from app.modules.astuces.catalogue import ASTUCES
from app.modules.astuces.models import AstuceEnvoyee
from app.modules.auth.models import Client
from app.modules.jarvis.models import Conversation
from app.modules.notifications.models import Notification
from app.modules.plans.models import Abonnement, Plan
from app.modules.relances.models import RelanceInactivite


def _client(db, email="astuce@example.com", inscrit_il_y_a=10, **champs):
    client = Client(
        email=email, mot_de_passe=get_password_hash("motdepasse123"), first_name="Awa", last_name="B",
        phone="+237600000000", est_actif=True, email_verifie=True,
        date_creation=maintenant_utc() - timedelta(days=inscrit_il_y_a), **champs,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def _notifications(db, client):
    return db.query(Notification).filter_by(id_utilisateur=client.id_client, type="ASTUCE").order_by(Notification.id_notification).all()


def test_une_astuce_par_passe_jamais_deux_fois_la_meme(db_session):
    awa = _client(db_session)
    for _ in range(3):
        service.envoyer_astuces_hebdomadaires(db_session)
    titres = [n.titre for n in _notifications(db_session, awa)]
    assert len(titres) == 3 and len(set(titres)) == 3
    assert titres[0] == ASTUCES[0].titre
    assert _notifications(db_session, awa)[0].lien == "/jarvis"


def test_astuce_sautee_si_la_fonctionnalite_est_deja_utilisee(db_session):
    awa = _client(db_session)
    db_session.add(Conversation(id_client=awa.id_client, titre="Budget"))
    db_session.commit()
    service.envoyer_astuces_hebdomadaires(db_session)
    assert _notifications(db_session, awa)[0].titre != ASTUCES[0].titre


def test_plus_rien_quand_tout_le_catalogue_est_envoye(db_session):
    awa = _client(db_session)
    for astuce in ASTUCES:
        db_session.add(AstuceEnvoyee(id_client=awa.id_client, code=astuce.code))
    db_session.commit()
    assert service.envoyer_astuces_hebdomadaires(db_session) == 0


def test_mention_offre_payante_si_le_plan_ne_l_inclut_pas(db_session):
    awa = _client(db_session)
    gratuit = db_session.query(Plan).filter_by(nom="GRATUIT").one()
    db_session.add(Abonnement(id_client=awa.id_client, id_plan=gratuit.id_plan, statut="ACTIF"))
    db_session.commit()
    service.envoyer_astuces_hebdomadaires(db_session)
    assert _notifications(db_session, awa)[0].message.endswith("Disponible avec les offres payantes.")


def test_clients_exclus(db_session):
    _client(db_session, "nouveau@example.com", inscrit_il_y_a=1)
    _client(db_session, "coupe@example.com", astuces_desactivees=True)
    _client(db_session, "suspendu@example.com", statut_compte="SUSPENDU")
    relance = _client(db_session, "relance@example.com")
    db_session.add(RelanceInactivite(id_client=relance.id_client, numero=1, token="t" * 43, profil="JAMAIS_COMMENCE"))
    db_session.commit()
    assert service.envoyer_astuces_hebdomadaires(db_session) == 0


def test_le_client_peut_couper_les_astuces(client, db_session):
    awa = _client(db_session)
    headers = {"Authorization": f"Bearer {create_access_token(subject=awa.id_client)}"}
    assert client.get("/api/v1/astuces/preference", headers=headers).json() == {"actives": True}
    assert client.put("/api/v1/astuces/preference", json={"actives": False}, headers=headers).json() == {"actives": False}
    db_session.refresh(awa)
    assert awa.astuces_desactivees is True
    assert service.envoyer_astuces_hebdomadaires(db_session) == 0
