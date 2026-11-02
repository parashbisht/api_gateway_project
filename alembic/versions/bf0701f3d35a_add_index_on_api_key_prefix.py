"""add index on api_key prefix

Revision ID: bf0701f3d35a
Revises:
Create Date: 2026-08-13 08:26:03.391201

"""
from typing import Sequence, Union

from alembic import op


revision: str = "bf0701f3d35a"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF to_regclass('api_keys') IS NOT NULL THEN
                CREATE INDEX IF NOT EXISTS ix_api_keys_prefix ON api_keys (prefix);
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_api_keys_prefix")
