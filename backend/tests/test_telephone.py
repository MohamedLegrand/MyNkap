import importlib.util
import pathlib

import pytest

from app.core.telephone import normaliser_telephone, telephone_valide

_MIGRATION = next(pathlib.Path("alembic/versions").glob("d1e5b3c7a9f2_*.py"))
_spec = importlib.util.spec_from_file_location("migration_telephones", _MIGRATION)
migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migration)


@pytest.mark.parametrize(
    "saisie, attendu",
    [
        ("+237655500393", "+237655500393"),
        ("+237 6 55 50 03 93", "+237655500393"),
        ("00237655500393", "+237655500393"),
        ("+237 0655500393", "+237655500393"),       # 0 local retiré
        ("655500393", "+237655500393"),             # ancienne appli, sans indicatif
        ("237655500393", "+237655500393"),
        ("+225 07 07 07 07 07", "+2250707070707"),  # Côte d'Ivoire : le 0 est conservé
        ("+221 77 123 45 67", "+221771234567"),
        ("+243 812 345 678", "+243812345678"),
    ],
)
def test_numeros_acceptes_et_mis_au_format(saisie, attendu):
    assert normaliser_telephone(saisie) == attendu


@pytest.mark.parametrize(
    "saisie, extrait",
    [
        ("+237 65550039", "9 chiffres"),            # trop court
        ("+237 566246900", "Cameroun"),             # un mobile camerounais ne commence pas par 5
        ("+33 612345678", "pas encore pris en charge"),
        ("abc", "Choisissez votre pays"),
        ("", "Choisissez votre pays"),
        ("12345", "Choisissez votre pays"),
    ],
)
def test_numeros_refuses_avec_un_message_clair(saisie, extrait):
    with pytest.raises(ValueError, match=extrait):
        normaliser_telephone(saisie)


def test_inscription_refuse_un_numero_invalide_avec_message_lisible(client):
    reponse = client.post(
        "/api/v1/auth/register",
        json={"email": "tel@example.com", "mot_de_passe": "motdepasse123",
              "first_name": "Awa", "last_name": "B", "phone": "+237 1234"},
    )
    assert reponse.status_code == 422
    assert "9 chiffres" in reponse.json()["detail"][0]["msg"]


def test_inscription_enregistre_le_format_international(client):
    from app.modules.auth.models import PendingInscription
    from tests.conftest import TestingSessionLocal
    client.post(
        "/api/v1/auth/register",
        json={"email": "tel2@example.com", "mot_de_passe": "motdepasse123",
              "first_name": "Awa", "last_name": "B", "phone": "+237 6 55 50 03 93"},
    )
    session = TestingSessionLocal()
    try:
        assert session.query(PendingInscription).filter_by(email="tel2@example.com").one().phone == "+237655500393"
    finally:
        session.close()


@pytest.mark.parametrize(
    "ancien, corrige",
    [
        ("-237 566246900", "+237566246900"),
        ("=237 655500393", "+237655500393"),
        ("641212750", "+237641212750"),
        ("0641212750", "+237641212750"),
        ("+237 6 55 50 03 93", "+237655500393"),
        ("00225 0707070707", "+2250707070707"),
        ("566246900", "566246900"),        # douteux : laissé tel quel
        ("12 34", "12 34"),
    ],
)
def test_migration_ne_corrige_que_les_cas_sans_doute(ancien, corrige):
    assert migration.corriger(ancien) == corrige


def test_signalement_admin():
    assert telephone_valide("+237655500393")
    assert not telephone_valide("+237566246900")
    assert not telephone_valide("566246900")
