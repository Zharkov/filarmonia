"""Добавляет poster_crop_* в events.

Ревизия: b1f6d8a2c459
Предыдущая: a9e4c2f7b038

Колонки poster_crop_* добавлены в модель Event позже ревизии 0023: рамка афиши
хранится как область интереса (центр даёт object-position в карточках), сервером
афиша не кропится. Рабочие базы, уже накатившие 0023 без этих колонок, получают
их здесь; в 0023 они тоже есть — batch_alter_table с существующими колонками
даст ошибку, поэтому проверка на месте.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = 'b1f6d8a2c459'
down_revision = 'a9e4c2f7b038'
branch_labels = None
depends_on = None

POSTER_COLUMNS = ('poster_crop_x', 'poster_crop_y', 'poster_crop_w', 'poster_crop_h', 'poster_crop_ratio')
FLOAT_DFLT = ('0.0', '0.0', '1.0', '1.0')  # x, y, w, h


def upgrade():
    bind = op.get_bind()
    existing = {c['name'] for c in inspect(bind).get_columns('events')}
    if set(POSTER_COLUMNS) <= existing:  # 0023 уже накатил их вместе с остальными
        return
    with op.batch_alter_table('events', schema=None) as batch_op:
        for i, name in enumerate(POSTER_COLUMNS[:4]):
            batch_op.add_column(
                sa.Column(name, sa.Float(), nullable=False, server_default=FLOAT_DFLT[i])
            )
        batch_op.add_column(
            sa.Column(POSTER_COLUMNS[4], sa.String(16), nullable=False, server_default='')
        )


def downgrade():
    bind = op.get_bind()
    existing = {c['name'] for c in inspect(bind).get_columns('events')}
    with op.batch_alter_table('events', schema=None) as batch_op:
        for name in reversed(POSTER_COLUMNS):
            if name in existing:
                batch_op.drop_column(name)
