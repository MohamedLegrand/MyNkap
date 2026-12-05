"""encouragements hebdomadaires aux clients reguliers

Revision ID: e2a6c8f4b0d7
Revises: d1e5b3c7a9f2
Create Date: 2026-12-05 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e2a6c8f4b0d7'
down_revision: Union[str, Sequence[str], None] = 'd1e5b3c7a9f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'encouragements_envoyes',
        sa.Column('id_encouragement', sa.Integer(), nullable=False),
        sa.Column('id_client', sa.Integer(), nullable=False),
        sa.Column('serie', sa.Integer(), nullable=False),
        sa.Column('jours_actifs', sa.Integer(), nullable=False),
        sa.Column('nb_operations', sa.Integer(), nullable=False),
        sa.Column('date_envoi', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_client'], ['clients.id_client'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id_encouragement'),
    )
    op.create_index(op.f('ix_encouragements_envoyes_id_encouragement'), 'encouragements_envoyes', ['id_encouragement'], unique=False)
    op.create_index(op.f('ix_encouragements_envoyes_id_client'), 'encouragements_envoyes', ['id_client'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_encouragements_envoyes_id_client'), table_name='encouragements_envoyes')
    op.drop_index(op.f('ix_encouragements_envoyes_id_encouragement'), table_name='encouragements_envoyes')
    op.drop_table('encouragements_envoyes')
