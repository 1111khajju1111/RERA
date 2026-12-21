"""rule_verification_evidence

Official clause text and link to the uploaded source document on every rule, so a rule can only be
VERIFIED with traceable evidence (see app/compliance/verification.py).

Revision ID: 8d4f2b6c1e57
Revises: 7c3e1f2a9b40
Create Date: 2026-12-21 08:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '8d4f2b6c1e57'
down_revision: Union[str, None] = '7c3e1f2a9b40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('compliance_rules', sa.Column('source_excerpt', sa.Text(), nullable=True))
    op.add_column('compliance_rules', sa.Column('source_regulation_id', sa.UUID(), nullable=True))
    op.create_foreign_key('fk_compliance_rules_source_regulation', 'compliance_rules', 'regulations',
                          ['source_regulation_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('fk_compliance_rules_source_regulation', 'compliance_rules', type_='foreignkey')
    op.drop_column('compliance_rules', 'source_regulation_id')
    op.drop_column('compliance_rules', 'source_excerpt')
