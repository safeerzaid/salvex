"""part_requests_guest_and_vehicle_details

Two changes the client asked for on 2026-11-30.

1. Spare part requests no longer need an account. Anyone on the website can ask for a part, so
   user_id becomes nullable and contact_name is added: when nobody is signed in there is no
   account to take the name from. Existing requests keep their user_id and their name is still
   read from that account.

2. The request carries more of the vehicle, so the team can find the right part first time:
   fuel type and transmission join make, model and year. Both are optional - a person asking for
   a mirror has no reason to know the gearbox - and are free text rather than an enum, because
   they are quoted back to the customer, not used in any rule.

Downgrade deletes guest requests: they have no account to attach to, so there is nowhere to put
them once the column is NOT NULL again.

Revision ID: e2b7f4a9c6d1
Revises: c7e4a9b2d5f8
Create Date: 2026-11-30 12:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e2b7f4a9c6d1'
down_revision: Union[str, None] = 'c7e4a9b2d5f8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. A request may come from someone who is not signed in.
    op.alter_column('part_requests', 'user_id', existing_type=sa.UUID(as_uuid=True), nullable=True)
    op.add_column('part_requests', sa.Column('contact_name', sa.String(length=120),
                                             server_default='', nullable=False))
    op.alter_column('part_requests', 'contact_name', server_default=None)

    # 2. More of the vehicle, so the team can identify the part.
    op.add_column('part_requests', sa.Column('vehicle_fuel_type', sa.String(length=40), nullable=True))
    op.add_column('part_requests', sa.Column('vehicle_transmission', sa.String(length=40), nullable=True))


def downgrade() -> None:
    op.drop_column('part_requests', 'vehicle_transmission')
    op.drop_column('part_requests', 'vehicle_fuel_type')
    op.drop_column('part_requests', 'contact_name')
    # Requests from people without an account cannot survive user_id becoming NOT NULL again.
    op.execute("DELETE FROM part_requests WHERE user_id IS NULL")
    op.alter_column('part_requests', 'user_id', existing_type=sa.UUID(as_uuid=True), nullable=False)
