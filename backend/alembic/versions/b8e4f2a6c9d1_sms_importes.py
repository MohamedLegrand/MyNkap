"""import des SMS d'opérateur : empreintes des SMS déjà traités

Revision ID: b8e4f2a6c9d1
Revises: a7d3e9c1f5b2
Create Date: 2026-12-20
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'b8e4f2a6c9d1'
down_revision: Union[str, Sequence[str], None] = 'a7d3e9c1f5b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'sms_importes',
        sa.Column('id_sms', sa.Integer(), nullable=False),
        sa.Column('id_client', sa.Integer(), nullable=False),
        sa.Column('empreinte', sa.String(length=64), nullable=False),
        sa.Column('statut', sa.String(length=20), nullable=False),
        sa.Column('id_transaction', sa.Integer(), nullable=True),
        sa.Column('date_import', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_client'], ['clients.id_client'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['id_transaction'], ['transactions.id_transaction']),
        sa.PrimaryKeyConstraint('id_sms'),
        sa.UniqueConstraint('id_client', 'empreinte', name='uq_sms_importes_client_empreinte'),
    )
    op.create_index(op.f('ix_sms_importes_id_sms'), 'sms_importes', ['id_sms'], unique=False)
    op.create_index(op.f('ix_sms_importes_id_client'), 'sms_importes', ['id_client'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_sms_importes_id_client'), table_name='sms_importes')
    op.drop_index(op.f('ix_sms_importes_id_sms'), table_name='sms_importes')
    op.drop_table('sms_importes')
