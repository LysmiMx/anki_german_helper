"""add_preposition_case_to_generated_cards

Revision ID: a1b2c3d4e5f6
Revises: 216b1270caf4, 4a7b6f0b2a11
Create Date: 2026-05-04 12:00:00.000000

Merge the two diverged heads (216b1270caf4 and 4a7b6f0b2a11) and add the
missing preposition/case columns that are present in the ORM model but were
never included in any prior migration.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = ('216b1270caf4', '4a7b6f0b2a11')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('generated_cards', sa.Column('preposition', sa.Text(), nullable=True))
    op.add_column('generated_cards', sa.Column('case', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('generated_cards', 'case')
    op.drop_column('generated_cards', 'preposition')
