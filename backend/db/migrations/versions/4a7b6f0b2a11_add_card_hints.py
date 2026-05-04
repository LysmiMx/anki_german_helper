"""add_card_hints

Revision ID: 4a7b6f0b2a11
Revises: e59bb54dcf40
Create Date: 2026-05-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4a7b6f0b2a11'
down_revision: Union[str, Sequence[str], None] = 'e59bb54dcf40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('generated_cards', sa.Column('sense_hint', sa.Text(), nullable=True))
    op.add_column('generated_cards', sa.Column('meaning_hint_ru', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('generated_cards', 'meaning_hint_ru')
    op.drop_column('generated_cards', 'sense_hint')
