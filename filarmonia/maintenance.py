"""Обслуживание каталога загрузок.

    python app.py thumbs              сделать уменьшенные копии для всех фото
    python app.py cleanup --dry-run   показать файлы, на которые никто не ссылается
    python app.py cleanup             удалить такие файлы
    python app.py purge               удалить обращения и ответы анкет старше срока хранения
"""
import os
import re

from .models import referenced_uploads
from . import utils

IMAGE_EXT = re.compile(r"\.(jpe?g|png|webp)$", re.I)
VARIANT = re.compile(r"-\d+w\.webp$")
# Копия с меткой кадра: «foto-1a2b-a1b2c3-400w.webp» (см. utils.crop_tag).
CROP_VARIANT = re.compile(r"^(?P<base>.+)-[0-9a-f]{6}-\d+w\.webp$")


def make_all_variants(app) -> int:
    """Уменьшенные копии для фото, загруженных до их появления, и для демо-картинок."""
    with app.app_context():
        folder = app.config["UPLOAD_FOLDER"]
        made = 0
        for name in sorted(os.listdir(folder)):
            if IMAGE_EXT.search(name) and not VARIANT.search(name):
                made += utils.make_variants(os.path.join(folder, name))
        return made


def unused_uploads(app) -> list:
    """Файлы каталога загрузок, на которые не ссылается ни одна запись базы.

    Уменьшенная копия считается занятой, пока жив её оригинал. Копия с меткой
    кадра (`<base>-<hex6>-400w.webp`) принадлежит тому же оригиналу, поэтому
    срезается и хвост с тегом: иначе `cleanup` удалил бы рабочие превью кадра.
    """
    with app.app_context():
        folder = app.config["UPLOAD_FOLDER"]
        used = referenced_uploads()
        used_stems = {name.rsplit(".", 1)[0] for name in used}
        used_variants = {
            utils.variant_name(name, w) for name in used for w in utils.VARIANT_WIDTHS
        }
        result = []
        for name in os.listdir(folder):
            if not os.path.isfile(os.path.join(folder, name)) or name.startswith("."):
                continue
            if name in used or name in used_variants:
                continue
            crop = CROP_VARIANT.match(name)
            if crop and crop.group("base") in used_stems:
                continue
            result.append(name)
        return sorted(result)


def cleanup(app, dry_run: bool = False) -> list:
    """Удаляет неиспользуемые файлы. Возвращает их список."""
    names = unused_uploads(app)
    if not dry_run:
        folder = app.config["UPLOAD_FOLDER"]
        for name in names:
            try:
                os.remove(os.path.join(folder, name))
            except OSError as error:
                print(f"Не удалось удалить {name}: {error}")
    return names


def purge(app) -> dict:
    """Удаляет по сроку хранения обработанные обращения и ответы анкет. Возвращает счётчики.

    Сроки — в «Настройках» (appeals_retention_years, surveys_retention_years).
    Предназначена для cron: сроки соблюдаются, даже если раздел обращений никто не открывает.
    """
    from .admin.appeals import purge_old_appeals
    from .admin.surveys import purge_old_surveys

    with app.app_context():
        return {"appeals": purge_old_appeals(), "surveys": purge_old_surveys()}
