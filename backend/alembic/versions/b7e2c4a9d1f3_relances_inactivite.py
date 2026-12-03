"""relances d'inactivite par e-mail + suivi de la derniere activite

Revision ID: b7e2c4a9d1f3
Revises: a1b2c3d4e5f6
Create Date: 2026-12-03 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b7e2c4a9d1f3'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('clients', sa.Column('derniere_activite', sa.DateTime(), nullable=True))
    op.add_column(
        'clients',
        sa.Column('relances_desactivees', sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_index(op.f('ix_clients_derniere_activite'), 'clients', ['derniere_activite'], unique=False)

    # Point de départ pour les comptes existants : la dernière ouverture de
    # session connue (refresh token le plus récent). Sans ça, tous les
    # clients, même actifs hier, seraient vus inactifs depuis leur
    # inscription et relancés dès la première nuit.
    op.execute(
        """
        UPDATE clients SET derniere_activite = sub.derniere
        FROM (
            SELECT id_client, MAX(date_creation) AS derniere
            FROM refresh_tokens GROUP BY id_client
        ) AS sub
        WHERE clients.id_client = sub.id_client
        """
    )

    op.create_table(
        'relances_inactivite',
        sa.Column('id_relance', sa.Integer(), nullable=False),
        sa.Column('id_client', sa.Integer(), nullable=False),
        sa.Column('numero', sa.Integer(), nullable=False),
        sa.Column('token', sa.String(length=64), nullable=False),
        sa.Column('profil', sa.String(length=30), nullable=False),
        sa.Column('raisons_proposees', sa.String(length=255), nullable=False),
        sa.Column('canaux', sa.String(length=30), nullable=False),
        sa.Column('canal_reponse', sa.String(length=10), nullable=True),
        sa.Column('date_envoi', sa.DateTime(), nullable=False),
        sa.Column('raisons', sa.String(length=255), nullable=True),
        sa.Column('commentaire', sa.Text(), nullable=True),
        sa.Column('date_reponse', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['id_client'], ['clients.id_client'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id_relance'),
    )
    op.create_index(op.f('ix_relances_inactivite_id_relance'), 'relances_inactivite', ['id_relance'], unique=False)
    op.create_index(op.f('ix_relances_inactivite_id_client'), 'relances_inactivite', ['id_client'], unique=False)
    op.create_index(op.f('ix_relances_inactivite_token'), 'relances_inactivite', ['token'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_relances_inactivite_token'), table_name='relances_inactivite')
    op.drop_index(op.f('ix_relances_inactivite_id_client'), table_name='relances_inactivite')
    op.drop_index(op.f('ix_relances_inactivite_id_relance'), table_name='relances_inactivite')
    op.drop_table('relances_inactivite')
    op.drop_index(op.f('ix_clients_derniere_activite'), table_name='clients')
    op.drop_column('clients', 'relances_desactivees')
    op.drop_column('clients', 'derniere_activite')
