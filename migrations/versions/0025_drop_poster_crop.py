"""Убирает poster_crop_* из events: афишу в панели не кадрируют.

Ревизия: c2a7e9b3d460
Предыдущая: b1f6d8a2c459

Решением от 2026-11-24 рамку афиши убрали из формы события полностью: афиша
показывается на странице целиком (object-fit: contain), сервером не кропится.
Колонки poster_crop_x/y/w/h/ratio остались незадействованными и удаляются.

upgrade идемпотентен: если колонок нет (например свежая база, собрана через
db.create_all после удаления полей из модели) — пропускаем.
"""
from alembic import op
from sqlalchemy import inspect


revision = 'c2a7e9b3d460'
down_revision = 'b1f6d8a2c459'
branch_labels = None
depends_on = None

POSTER_COLUMNS = ('poster_crop_x', 'poster_crop_y', 'poster_crop_w',
                  'poster_crop_h', 'poster_crop_ratio')

# Восстановление при downgrade: доли ∈ [0; 1], полный кадр по умолчанию
FLOAT_DFLT = ('0.0', '0.0', '1.0', '1.0')  # x, y, w, h


def upgrade():
    bind = op.get_bind()
    existing = {c['name'] for c in inspect(bind).get_columns('events')}
    missing = [n for n in POSTER_COLUMNS if n not in existing]
    if len(missing) == len(POSTER_COLUMNS):  # колонок уже нет — ничего делать
        return
    with op.batch_alter_table('events', schema=None) as batch_op:
        for name in reversed(POSTER_COLUMNS):
            if name in existing:
                batch_op.drop_column(name)


def downgrade():
    import sqlalchemy as sa
    bind = op.get_bind()
    existing = {c['name'] for c in inspect(bind).get_columns('events')}
    with op.batch_alter_table('events', schema=None) as batch_op:
        for i, name in enumerate(POSTER_COLUMNS[:4]):
            if name not in existing:
                batch_op.add_column(
                    sa.Column(name, sa.Float(), nullable=False, server_default=FLOAT_DFLT[i])
                )
        if POSTER_COLUMNS[4] not in existing:
            batch_op.add_column(
                sa.Column(POSTER_COLUMNS[4], sa.String(16), nullable=False, server_default='')
            )
