"""scope_stable_id_unique_to_session

Revision ID: 216b1270caf4
Revises: e59bb54dcf40
Create Date: 2026-05-04 01:13:03.788065

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '216b1270caf4'
down_revision: Union[str, Sequence[str], None] = 'e59bb54dcf40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Replace global unique(stable_id) with unique(session_id, stable_id)."""
    with op.batch_alter_table('generated_cards', schema=None) as batch_op:
        batch_op.drop_index('ix_generated_cards_stable_id')
        batch_op.create_index('ix_generated_cards_stable_id', ['stable_id'], unique=False)
        batch_op.create_unique_constraint(
            'uq_generated_cards_session_stable_id', ['session_id', 'stable_id']
        )


def downgrade() -> None:
    """Revert to global unique(stable_id)."""
    with op.batch_alter_table('generated_cards', schema=None) as batch_op:
        batch_op.drop_constraint('uq_generated_cards_session_stable_id', type_='unique')
        batch_op.drop_index('ix_generated_cards_stable_id')
        batch_op.create_index('ix_generated_cards_stable_id', ['stable_id'], unique=True)
