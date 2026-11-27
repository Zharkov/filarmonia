"""Точки фокуса картинок: голову музыканта не должна резать плитка.

Ревизия: e7a1b2c3d431
Предыдущая: d6f0a3b4c520
Создана: 2026-11-17 10:30:00

Сайт показывает картинки обложек в плитках фиксированной пропорции с
обрезкой (object-fit: cover), и лицо попадало за край. Схема: доли ширины и
высоты от 0 до 1, которые редактор отмечает на картинке, а шаблон превращает
в object-position. 0.5 — центр, прежнее поведение.
  events        poster_fx, poster_fy, cover_fx, cover_fy (пары раздельны:
                афиша вертикальная, фото горизонтальное)
  news          focal_x, focal_y
  collectives   focal_x, focal_y
  media_items   focal_x, focal_y
  Баннеры не трогаем: логотипы партнёров показываются целиком, их кадрировать
  нельзя (см. 0020 — там aspect_ratio и display_mode).
"""
from alembic import op
import sqlalchemy as sa


revision = 'e7a1b2c3d431'
down_revision = 'd6f0a3b4c520'
branch_labels = None
depends_on = None

# Таблица и её focal-колонки; у событий пары свои для афиши и фото
FOCAL_COLUMNS = [
    ('events', ('poster_fx', 'poster_fy', 'cover_fx', 'cover_fy')),
    ('news', ('focal_x', 'focal_y')),
    ('collectives', ('focal_x', 'focal_y')),
    ('media_items', ('focal_x', 'focal_y')),
]


def upgrade():
    for table, columns in FOCAL_COLUMNS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            for name in columns:
                batch_op.add_column(sa.Column(name, sa.Float(), nullable=False, server_default='0.5'))


def downgrade():
    for table, columns in FOCAL_COLUMNS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            for name in reversed(columns):
                batch_op.drop_column(name)
