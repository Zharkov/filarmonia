"""Прямоугольное кадрирование картинок: редактор выделяет область, сайт показывает её.

Ревизия: a9e4c2f7b038
Предыдущая: f8c3d5e7b921
Создана: 2026-11-19 10:00:00

Схема: доли ширины и высоты прямоугольника (x, y, w, h) ∈ [0; 1].
Полный кадр (0, 0, 1, 1) — значение по умолчанию и server_default, поэтому
существующие записи не меняются и не попадают в ветку пересборки копий.

  events        cover_crop_x/y/w/h/ratio, poster_crop_x/y/w/h/ratio (для фото карточки и афиши)
  news          crop_x/y/w/h, crop_ratio
  collectives   crop_x/y/w/h, crop_ratio
  media_items   crop_x/y/w/h, crop_ratio

  poster_crop_* — для афиши: сервером не кропится, применяется через CSS object-position
  (рамка → центр → focal). Это позволяет редактору задать область интереса даже для
  вертикальной афиши, которая показывается целиком (object-fit: contain).

  Примечание: в рабочих базах, накативших раннюю версию 0023 без poster_crop_*,
  колонки добавляет ревизия 0024_poster_crop.
"""
from alembic import op
import sqlalchemy as sa


revision = 'a9e4c2f7b038'
down_revision = 'f8c3d5e7b921'
branch_labels = None
depends_on = None

# Таблицы и колонки; у событий два префикса: cover_ для фото, poster_ для афиши.
# В downgrade 0023 дропает только cover_crop_* — poster_crop_* был добавлен в 0024,
# и при цепочке downgrade head→0023 колонки poster_crop_* уже удалены 0024 downgrade.
CROP_COLUMNS = [
    ('events', ('cover_crop_x', 'cover_crop_y', 'cover_crop_w', 'cover_crop_h', 'cover_crop_ratio')),
    ('news', ('crop_x', 'crop_y', 'crop_w', 'crop_h', 'crop_ratio')),
    ('collectives', ('crop_x', 'crop_y', 'crop_w', 'crop_h', 'crop_ratio')),
    ('media_items', ('crop_x', 'crop_y', 'crop_w', 'crop_h', 'crop_ratio')),
]

# Дефолты для дробных и строковых колонок
FLOAT_DFLT = ('0.0', '0.0', '1.0', '1.0')  # x, y, w, h
STRING_DFLT = ('',)  # ratio


def upgrade():
    for table, columns in CROP_COLUMNS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            for i, name in enumerate(columns[:4]):
                server_default = FLOAT_DFLT[i]
                batch_op.add_column(
                    sa.Column(name, sa.Float(), nullable=False, server_default=server_default)
                )
            batch_op.add_column(
                sa.Column(columns[-1], sa.String(16), nullable=False, server_default=STRING_DFLT[0])
            )


def downgrade():
    for table, columns in CROP_COLUMNS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            for name in reversed(columns):
                batch_op.drop_column(name)
