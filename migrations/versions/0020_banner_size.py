"""Размер баннера ленты партнёров: соотношение сторон и режим заполнения.

Ревизия: d6f0a3b4c520
Предыдущая: a1b2c3d4e5f6
Создана: 2026-11-17 10:00:00

Плитки ленты на главной имели общую ширину, а картинка с прозрачным фоном
оставалась вписанной в центр — вокруг неё пустело место. Схема:
  banners  aspect_ratio («16:9», «1:1», «4:3»; пусто — ширина по картинке)
           display_mode (cover — заполнить плитку, contain — вписать целиком)

Существующие баннеры получают cover: так лента закрывает своё место, как
просил заказчик; отдельный логотип режим меняется в панели.
"""
from alembic import op
import sqlalchemy as sa


revision = 'd6f0a3b4c520'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('banners', schema=None) as batch_op:
        batch_op.add_column(sa.Column('aspect_ratio', sa.String(length=20), nullable=False,
                                      server_default=''))
        batch_op.add_column(sa.Column('display_mode', sa.String(length=20), nullable=False,
                                      server_default='cover'))


def downgrade():
    with op.batch_alter_table('banners', schema=None) as batch_op:
        batch_op.drop_column('display_mode')
        batch_op.drop_column('aspect_ratio')
