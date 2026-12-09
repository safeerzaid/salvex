"""add_email_failures

Emails that could not be delivered, so administrators can see them (the user is never told).

Revision ID: f3a9c1e7b2d4
Revises: e2b7f4a9c6d1
Create Date: 2026-12-09 12:00:00.000000

Deployment note: only ADDS one table. Existing rows are not changed.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'f3a9c1e7b2d4'
down_revision: Union[str, None] = 'e2b7f4a9c6d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('email_failures',
    sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('purpose', sa.String(length=40), nullable=False),
    sa.Column('recipient_email', sa.String(length=254), nullable=False),
    sa.Column('error_class', sa.String(length=100), nullable=False),
    sa.Column('error_message', sa.String(length=1000), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_email_failures_created_at'), 'email_failures', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_email_failures_created_at'), table_name='email_failures')
    op.drop_table('email_failures')
