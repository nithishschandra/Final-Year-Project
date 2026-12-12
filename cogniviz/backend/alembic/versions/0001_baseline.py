"""baseline: empty schema to verify database connectivity

Revision ID: 0001_baseline
Revises:
Create Date: 2026-01-01 00:00:00

"""
from typing import Sequence, Union

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Business tables (users, workspaces, datasets...) are added in later phases.
    pass


def downgrade() -> None:
    pass
