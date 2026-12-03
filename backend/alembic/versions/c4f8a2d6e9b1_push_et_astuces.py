"""notifications push (appareils) et astuces le saviez-vous

Revision ID: c4f8a2d6e9b1
Revises: b7e2c4a9d1f3
Create Date: 2026-12-03 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4f8a2d6e9b1'
down_revision: Union[str, Sequence[str], None] = 'b7e2c4a9d1f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'appareils_push',
        sa.Column('id_appareil', sa.Integer(), nullable=False),
        sa.Column('id_client', sa.Integer(), nullable=False),
        sa.Column('token', sa.String(length=512), nullable=False),
        sa.Column('plateforme', sa.String(length=20), nullable=False),
        sa.Column('date_creation', sa.DateTime(), nullable=False),
        sa.Column('date_derniere_utilisation', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_client'], ['clients.id_client'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id_appareil'),
    )
    op.create_index(op.f('ix_appareils_push_id_appareil'), 'appareils_push', ['id_appareil'], unique=False)
    op.create_index(op.f('ix_appareils_push_id_client'), 'appareils_push', ['id_client'], unique=False)
    op.create_index(op.f('ix_appareils_push_token'), 'appareils_push', ['token'], unique=True)

    op.create_table(
        'astuces_envoyees',
        sa.Column('id_astuce_envoyee', sa.Integer(), nullable=False),
        sa.Column('id_client', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=40), nullable=False),
        sa.Column('date_envoi', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_client'], ['clients.id_client'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id_astuce_envoyee'),
        sa.UniqueConstraint('id_client', 'code', name='uq_astuce_client_code'),
    )
    op.create_index(op.f('ix_astuces_envoyees_id_astuce_envoyee'), 'astuces_envoyees', ['id_astuce_envoyee'], unique=False)
    op.create_index(op.f('ix_astuces_envoyees_id_client'), 'astuces_envoyees', ['id_client'], unique=False)

    op.add_column(
        'clients',
        sa.Column('astuces_desactivees', sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column('clients', 'astuces_desactivees')
    op.drop_index(op.f('ix_astuces_envoyees_id_client'), table_name='astuces_envoyees')
    op.drop_index(op.f('ix_astuces_envoyees_id_astuce_envoyee'), table_name='astuces_envoyees')
    op.drop_table('astuces_envoyees')
    op.drop_index(op.f('ix_appareils_push_token'), table_name='appareils_push')
    op.drop_index(op.f('ix_appareils_push_id_client'), table_name='appareils_push')
    op.drop_index(op.f('ix_appareils_push_id_appareil'), table_name='appareils_push')
    op.drop_table('appareils_push')
