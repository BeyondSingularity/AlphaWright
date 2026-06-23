"""Добавление столбца ai_summary в таблицу replays.

Идентификатор миграции: 438537386ce2
Предыдущая миграция: 46bf47fac2f9
Дата создания миграции: 2026-06-15 22:20:53.759149

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '438537386ce2'
down_revision: Union[str, Sequence[str], None] = '46bf47fac2f9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Применение изменений к схеме базы данных."""
    op.add_column(
        'replays',
        sa.Column('ai_summary', sa.JSON(), server_default=sa.text("'{}'"), nullable=False),
    )


def downgrade() -> None:
    """Откат изменений схемы базы данных."""
    op.drop_column('replays', 'ai_summary')
