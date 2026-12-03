"""met au format international les numeros de telephone deja enregistres

Revision ID: d1e5b3c7a9f2
Revises: c4f8a2d6e9b1
Create Date: 2026-12-03 15:00:00

Avant le sélecteur de pays, le numéro était enregistré tel que tapé
(« -237 566246900 », « 641212750 », « =237… »). On ne corrige que ce qui
ne fait aucun doute :
- caractères parasites retirés (espaces, tirets, points, « = », parenthèses) ;
- « 00… » devient « +… » ;
- « 237 » + 9 chiffres devient « +237… » ;
- 9 chiffres commençant par 2 ou 6 (avec ou sans 0 devant) : numéro
  camerounais, devient « +237… ».
Tout le reste est laissé tel quel ; l'admin le voit signalé « à vérifier »
dans la liste des clients.

Logique recopiée ici (et non importée de app.core.telephone) : une
migration doit rester identique même si le code de l'application évolue.
"""
import re
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd1e5b3c7a9f2'
down_revision: Union[str, Sequence[str], None] = 'c4f8a2d6e9b1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_SEPARATEURS = re.compile(r"[\s\-.=()/]")


def corriger(numero):
    if not numero:
        return numero
    brut = _SEPARATEURS.sub("", numero.strip())
    if brut.startswith("00"):
        brut = "+" + brut[2:]
    if re.fullmatch(r"\+\d{8,15}", brut):
        return brut
    if re.fullmatch(r"237\d{9}", brut):
        return "+" + brut
    if re.fullmatch(r"0?[26]\d{8}", brut):
        return "+237" + brut.lstrip("0")
    return numero


def upgrade() -> None:
    connexion = op.get_bind()
    for table, cle in (("clients", "id_client"), ("inscriptions_en_attente", "id_inscription")):
        lignes = connexion.execute(sa.text(f"SELECT {cle}, phone FROM {table}")).fetchall()
        for identifiant, numero in lignes:
            corrige = corriger(numero)
            if corrige != numero:
                connexion.execute(
                    sa.text(f"UPDATE {table} SET phone = :phone WHERE {cle} = :id"),
                    {"phone": corrige, "id": identifiant},
                )


def downgrade() -> None:
    # Les anciennes saisies ne sont pas conservées : rien à restaurer.
    pass
