"""manual payment fields

Revision ID: a1b2c3d4e5f6
Revises: 10710e1e9a0b
Create Date: 2026-07-22 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '10710e1e9a0b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('payments', sa.Column('recorded_by', postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column('payments', sa.Column('note', sa.Text(), nullable=True))
    op.add_column('payments', sa.Column('review_comment', sa.Text(), nullable=True))
    op.create_foreign_key(
        'payments_recorded_by_fkey', 'payments', 'users', ['recorded_by'], ['id']
    )


def downgrade() -> None:
    op.drop_constraint('payments_recorded_by_fkey', 'payments', type_='foreignkey')
    op.drop_column('payments', 'review_comment')
    op.drop_column('payments', 'note')
    op.drop_column('payments', 'recorded_by')
