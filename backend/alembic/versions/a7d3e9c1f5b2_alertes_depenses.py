"""alertes de dépenses : historique et préférence client

Revision ID: a7d3e9c1f5b2
Revises: e2a6c8f4b0d7
Create Date: 2026-12-05
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'a7d3e9c1f5b2'
down_revision: Union[str, Sequence[str], None] = 'e2a6c8f4b0d7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'alertes_depenses_envoyees',
        sa.Column('id_alerte', sa.Integer(), nullable=False),
        sa.Column('id_client', sa.Integer(), nullable=False),
        sa.Column('type', sa.String(length=20), nullable=False),
        sa.Column('cle', sa.String(length=120), nullable=False),
        sa.Column('mois', sa.String(length=7), nullable=False),
        sa.Column('par_email', sa.Boolean(), nullable=False),
        sa.Column('date_envoi', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_client'], ['clients.id_client'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id_alerte'),
    )
    op.create_index(op.f('ix_alertes_depenses_envoyees_id_alerte'), 'alertes_depenses_envoyees', ['id_alerte'], unique=False)
    op.create_index(op.f('ix_alertes_depenses_envoyees_id_client'), 'alertes_depenses_envoyees', ['id_client'], unique=False)
    op.add_column(
        'clients',
        sa.Column('alertes_depenses_desactivees', sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column('clients', 'alertes_depenses_desactivees')
    op.drop_index(op.f('ix_alertes_depenses_envoyees_id_client'), table_name='alertes_depenses_envoyees')
    op.drop_index(op.f('ix_alertes_depenses_envoyees_id_alerte'), table_name='alertes_depenses_envoyees')
    op.drop_table('alertes_depenses_envoyees')
