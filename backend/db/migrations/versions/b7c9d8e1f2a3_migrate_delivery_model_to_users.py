"""Migrate role-oriented recipient schema to generic user/bridge vocabulary.

Revision ID: b7c9d8e1f2a3
Revises: a1b2c3d4e5f6
Create Date: 2026-05-04 00:00:00.000000

- rename recipients table to users
- rename sessions.owner_id to sessions.created_by_user_id
- rename delivery_records.recipient_id to delivery_records.recipient_user_id
- rename bridge_tokens.recipient_id to bridge_tokens.user_id
- rename settings.owner_id to settings.user_id
- drop recipients/users.is_owner
- create bridges table
- add nullable delivery_records.target_bridge_id FK to bridges.id
- retain delivery_records.claimed_by_bridge_id as nullable string lease/import tracking
"""

from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b7c9d8e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    op.rename_table("recipients", "users")

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("is_owner")

    op.create_table(
        "bridges",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("bridge_id", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_bridges_user_id"), "bridges", ["user_id"], unique=False)

    existing_bridges = bind.execute(
        sa.text(
            """
            SELECT DISTINCT recipient_id AS user_id, bridge_id
            FROM bridge_tokens
            WHERE bridge_id IS NOT NULL AND bridge_id != ''
            """
        )
    ).mappings()
    for bridge in existing_bridges:
        bind.execute(
            sa.text(
                """
                INSERT INTO bridges (id, user_id, bridge_id, is_active, created_at)
                VALUES (:id, :user_id, :bridge_id, 1, CURRENT_TIMESTAMP)
                """
            ),
            {
                "id": str(uuid.uuid4()),
                "user_id": bridge["user_id"],
                "bridge_id": bridge["bridge_id"],
            },
        )

    with op.batch_alter_table("bridge_tokens", schema=None) as batch_op:
        batch_op.drop_index("ix_bridge_tokens_recipient_id")
        batch_op.alter_column(
            "recipient_id",
            new_column_name="user_id",
            existing_type=sa.String(length=36),
            existing_nullable=False,
        )
    op.create_index("ix_bridge_tokens_user_id", "bridge_tokens", ["user_id"], unique=False)

    with op.batch_alter_table("sessions", schema=None) as batch_op:
        batch_op.drop_index("ix_sessions_owner_id")
        batch_op.alter_column(
            "owner_id",
            new_column_name="created_by_user_id",
            existing_type=sa.String(length=36),
            existing_nullable=False,
        )
    op.create_index("ix_sessions_created_by_user_id", "sessions", ["created_by_user_id"], unique=False)

    with op.batch_alter_table("delivery_records", schema=None) as batch_op:
        batch_op.drop_index("ix_delivery_records_recipient_id")
        batch_op.drop_constraint("uq_delivery_card_recipient", type_="unique")
        batch_op.alter_column(
            "recipient_id",
            new_column_name="recipient_user_id",
            existing_type=sa.String(length=36),
            existing_nullable=False,
        )
        batch_op.add_column(sa.Column("target_bridge_id", sa.String(length=36), nullable=True))
        batch_op.create_unique_constraint("uq_delivery_card_user", ["card_id", "recipient_user_id"])
        batch_op.create_foreign_key(
            "fk_delivery_records_target_bridge_id_bridges", "bridges", ["target_bridge_id"], ["id"]
        )
    op.create_index(
        "ix_delivery_records_recipient_user_id", "delivery_records", ["recipient_user_id"], unique=False
    )

    with op.batch_alter_table("settings", schema=None) as batch_op:
        batch_op.drop_index("ix_settings_owner_id")
        batch_op.alter_column(
            "owner_id",
            new_column_name="user_id",
            existing_type=sa.String(length=36),
            existing_nullable=False,
        )
    op.create_index("ix_settings_user_id", "settings", ["user_id"], unique=True)


def downgrade() -> None:
    op.rename_table("users", "recipients")

    with op.batch_alter_table("settings", schema=None) as batch_op:
        batch_op.drop_index("ix_settings_user_id")
        batch_op.alter_column(
            "user_id",
            new_column_name="owner_id",
            existing_type=sa.String(length=36),
            existing_nullable=False,
        )
    op.create_index("ix_settings_owner_id", "settings", ["owner_id"], unique=True)

    with op.batch_alter_table("delivery_records", schema=None) as batch_op:
        batch_op.drop_index("ix_delivery_records_recipient_user_id")
        batch_op.drop_constraint("fk_delivery_records_target_bridge_id_bridges", type_="foreignkey")
        batch_op.drop_constraint("uq_delivery_card_user", type_="unique")
        batch_op.drop_column("target_bridge_id")
        batch_op.alter_column(
            "recipient_user_id",
            new_column_name="recipient_id",
            existing_type=sa.String(length=36),
            existing_nullable=False,
        )
        batch_op.create_unique_constraint("uq_delivery_card_recipient", ["card_id", "recipient_id"])
    op.create_index("ix_delivery_records_recipient_id", "delivery_records", ["recipient_id"], unique=False)

    with op.batch_alter_table("sessions", schema=None) as batch_op:
        batch_op.drop_index("ix_sessions_created_by_user_id")
        batch_op.alter_column(
            "created_by_user_id",
            new_column_name="owner_id",
            existing_type=sa.String(length=36),
            existing_nullable=False,
        )
    op.create_index("ix_sessions_owner_id", "sessions", ["owner_id"], unique=False)

    with op.batch_alter_table("bridge_tokens", schema=None) as batch_op:
        batch_op.drop_index("ix_bridge_tokens_user_id")
        batch_op.alter_column(
            "user_id",
            new_column_name="recipient_id",
            existing_type=sa.String(length=36),
            existing_nullable=False,
        )
    op.create_index("ix_bridge_tokens_recipient_id", "bridge_tokens", ["recipient_id"], unique=False)

    op.drop_index(op.f("ix_bridges_user_id"), table_name="bridges")
    op.drop_table("bridges")

    with op.batch_alter_table("recipients", schema=None) as batch_op:
        batch_op.add_column(sa.Column("is_owner", sa.Boolean(), nullable=False, server_default=sa.false()))
