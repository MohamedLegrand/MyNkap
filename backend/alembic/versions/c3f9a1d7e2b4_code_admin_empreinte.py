"""double authentification admin : otp_code assez large pour une empreinte HMAC

Revision ID: c3f9a1d7e2b4
Revises: b8e4f2a6c9d1
Create Date: 2026-12-20
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'c3f9a1d7e2b4'
down_revision: Union[str, Sequence[str], None] = 'b8e4f2a6c9d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('utilisateurs', 'otp_code', existing_type=sa.String(length=6), type_=sa.String(length=64),
                    existing_nullable=True)


def downgrade() -> None:
    op.execute("UPDATE utilisateurs SET otp_code = NULL WHERE length(otp_code) > 6")
    op.alter_column('utilisateurs', 'otp_code', existing_type=sa.String(length=64), type_=sa.String(length=6),
                    existing_nullable=True)
