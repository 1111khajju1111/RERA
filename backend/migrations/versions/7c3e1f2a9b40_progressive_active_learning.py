"""progressive_active_learning

Adds the human-in-the-loop learning cycle of the base paper (Al-Turki et al. 2024, Sec. III-C):
the original machine prediction and its confidence on every RuleDraft, and a table of learning rounds.

Revision ID: 7c3e1f2a9b40
Revises: 2b9c7d9a9783
Create Date: 2026-12-20 22:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '7c3e1f2a9b40'
down_revision: Union[str, None] = '2b9c7d9a9783'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('rule_drafts', sa.Column('original_rase', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('rule_drafts', sa.Column('confidence', sa.Float(), nullable=True))
    op.add_column('rule_drafts', sa.Column('confidence_pool', sa.String(length=10), nullable=True))
    op.add_column('rule_drafts', sa.Column('confidence_signals', postgresql.JSONB(astext_type=sa.Text()),
                                           server_default=sa.text("'{}'::jsonb"), nullable=False))
    op.add_column('rule_drafts', sa.Column('learning_round', sa.Integer(), server_default='0', nullable=False))
    op.add_column('rule_drafts', sa.Column('examples_used', sa.Integer(), server_default='0', nullable=False))
    op.create_index(op.f('ix_rule_drafts_confidence_pool'), 'rule_drafts', ['confidence_pool'], unique=False)
    op.execute("UPDATE rule_drafts SET original_rase = rase_spec WHERE original_rase IS NULL")

    op.create_table('rase_learning_rounds',
    sa.Column('round_number', sa.Integer(), nullable=False),
    sa.Column('started_by', sa.UUID(), nullable=True),
    sa.Column('approved_examples', sa.Integer(), nullable=False),
    sa.Column('lexicon_size', sa.Integer(), nullable=False),
    sa.Column('redrafted', sa.Integer(), nullable=False),
    sa.Column('pool_counts', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['started_by'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_rase_learning_rounds_round_number'), 'rase_learning_rounds', ['round_number'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_rase_learning_rounds_round_number'), table_name='rase_learning_rounds')
    op.drop_table('rase_learning_rounds')
    op.drop_index(op.f('ix_rule_drafts_confidence_pool'), table_name='rule_drafts')
    for col in ('examples_used', 'learning_round', 'confidence_signals', 'confidence_pool', 'confidence', 'original_rase'):
        op.drop_column('rule_drafts', col)
