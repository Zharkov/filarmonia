"""Серверное кадрирование картинок (правка №5, вариант B).

Покрытие: миграция 0023, миксин HasCrop, variant_name / make_variants,
crop_rect / crop_changed / apply_crop, сохранение кадра в событиях,
маршрут /admin/media/<id>/crop, unused_uploads.
"""
import importlib.util
import os
import re
import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest

from conftest import create_event, login, png, text

from filarmonia import create_app, migrate
from filarmonia.models import (
    Collective, db, Event, MediaItem, News, Setting,
)

ROOT = Path(__file__).resolve().parent.parent
VERSIONS = ROOT / "migrations" / "versions"

REV_0022 = "f8c3d5e7b921"


def _load_migration(filename):
    spec = importlib.util.spec_from_file_location("m", str(VERSIONS / filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _migration_env(tmp_path):
    from alembic import command

    path = tmp_path / "mig.db"
    app = create_app(SQLALCHEMY_DATABASE_URI="sqlite:///" + str(path),
                     UPLOAD_FOLDER=str(tmp_path / "up"), TESTING=True, SECRET_KEY="x")
    return app, command, migrate.alembic_config(app), path


def _columns(path, table):
    con = sqlite3.connect(path)
    try:
        return [r[1] for r in con.execute(f"PRAGMA table_info({table})").fetchall()]
    finally:
        con.close()


def ev_cover_name(app, event_id) -> str:
    """Имя сохранённого файла cover: оно содержит случайный суффикс, поэтому берём из базы."""
    from filarmonia.models import Event

    with app.app_context():
        return db.session.get(Event, event_id).cover


# ==================== 1. Миграция 0023 ====================

def test_migration_0023_crop_columns(tmp_path):
    """0023: crop-колонки в events/news/collectives/media_items,
    server_default (0,0,1,1,''), downgrade откатывает, upgrade идемпотентен."""
    app, command, cfg, path = _migration_env(tmp_path)
    command.upgrade(cfg, REV_0022)
    # У событий кадр обложки — с префиксом cover_, у остальных без префикса
    plain = ("news", "collectives", "media_items")
    for table in plain:
        assert "crop_x" not in _columns(path, table), table
    assert "cover_crop_x" not in _columns(path, "events")
    assert "crop_x" not in _columns(path, "events")

    # Существующие строки до появления колонок (у всех NOT NULL-колонки без
    # server_default в 0001 — их задаём явно)
    con = sqlite3.connect(path)
    con.execute("insert into news(title,slug,is_published,show_media) values('Н','n',1,1)")
    con.execute("insert into collectives(name,slug,is_published) values('О','o',1)")
    con.execute("insert into events(title,slug,starts_at,is_published,show_pushkin,"
                "show_benefits,show_media,is_new,is_featured) "
                "values('К','k','2030-01-01',1,0,1,1,0,0)")
    con.execute("insert into media_items(kind,file) values('photo','f.jpg')")
    con.commit()
    con.close()

    command.upgrade(cfg, "head")
    for table in plain:
        assert "crop_x" in _columns(path, table), table
    assert "cover_crop_x" in _columns(path, "events")

    con = sqlite3.connect(path)
    for table in plain:
        row = con.execute(f"select crop_x, crop_y, crop_w, crop_h, crop_ratio from {table}").fetchone()
        assert row == (0.0, 0.0, 1.0, 1.0, ""), f"{table}: {row}"
    row = con.execute(
        "select cover_crop_x, cover_crop_y, cover_crop_w, cover_crop_h, cover_crop_ratio "
        "from events"
    ).fetchone()
    assert row == (0.0, 0.0, 1.0, 1.0, ""), f"events: {row}"
    con.close()

    command.downgrade(cfg, REV_0022)
    for table in plain:
        assert "crop_x" not in _columns(path, table), table
    assert "cover_crop_x" not in _columns(path, "events")

    command.upgrade(cfg, "head")  # повторный upgrade без ошибок
    for table in plain:
        assert "crop_x" in _columns(path, table), table
    assert "cover_crop_x" in _columns(path, "events")


# ==================== 2. variant_name ====================

class TestVariantName:
    @pytest.mark.parametrize(
        "name,width,tag,expected",
        [
            ("foto-1a2b.jpg", 400, "", "foto-1a2b-400w.webp"),
            ("foto-1a2b.jpg", 1920, "", "foto-1a2b-1920w.webp"),
            ("big.png", 800, "a1b2c3", "big-a1b2c3-800w.webp"),
            ("x.jpg", 400, "abcdef", "x-abcdef-400w.webp"),
        ],
    )
    def test_variant_name(self, name, width, tag, expected):
        from filarmonia import utils

        result = utils.variant_name(name, width, tag)
        assert result == expected

    def test_empty_tag_backwards_compatible(self):
        """Пустой tag → байт-в-байт прежняя строка."""
        from filarmonia import utils

        old = utils.variant_name("foto-1a2b.jpg", 400)
        new = utils.variant_name("foto-1a2b.jpg", 400, "")
        assert old == new

    def test_tag_contains_hex6(self):
        """Непустой tag содержит «-<hex>-» между именем и шириной."""
        from filarmonia import utils

        result = utils.variant_name("photo.jpg", 800, "a1b2c3")
        assert "-a1b2c3-" in result


# ==================== 3. crop_rect ====================

class TestCropRect:
    def test_normal_values(self):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "0.1"), ("crop_y", "0.2"),
                       ("crop_w", "0.5"), ("crop_h", "0.6")])
        result = crop_rect(d, "crop")
        assert result[:4] == (0.1, 0.2, 0.5, 0.6)
        assert result[4] == ""  # ratio не передан

    def test_valid_ratio(self):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "0.1"), ("crop_y", "0.2"),
                       ("crop_w", "0.5"), ("crop_h", "0.6"),
                       ("crop_ratio", "16:9")])
        result = crop_rect(d, "crop")
        assert result[4] == "16:9"

    @pytest.mark.parametrize("ratio", ("16:9", "16:10", "4:3", "1:1", "3:4", "free", "full", ""))
    def test_ratio_whitelist(self, ratio):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "0"), ("crop_y", "0"),
                       ("crop_w", "1"), ("crop_h", "1"),
                       ("crop_ratio", ratio)])
        result = crop_rect(d, "crop")
        assert result[4] == ratio

    def test_invalid_ratio_empty(self):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "0"), ("crop_y", "0"),
                       ("crop_w", "1"), ("crop_h", "1"),
                       ("crop_ratio", "bad:value")])
        result = crop_rect(d, "crop")
        assert result[4] == ""

    def test_negative_values_full(self):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "-0.5"), ("crop_y", "0"),
                       ("crop_w", "0.5"), ("crop_h", "0.5")])
        result = crop_rect(d, "crop")
        assert result[:4] == (0.0, 0.0, 1.0, 1.0)

    def test_over_1_values_full(self):
        """Значение > 1 — мусор из формы, кадр становится полным (0,0,1,1)."""
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "2"), ("crop_y", "3"),
                       ("crop_w", "0.5"), ("crop_h", "0.5")])
        result = crop_rect(d, "crop")
        assert result[:4] == (0.0, 0.0, 1.0, 1.0)

    def test_rubbish_full(self):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "abc"), ("crop_y", "def"),
                       ("crop_w", "1"), ("crop_h", "1")])
        result = crop_rect(d, "crop")
        assert result[:4] == (0.0, 0.0, 1.0, 1.0)

    def test_empty_form_full(self):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        result = crop_rect(MultiDict())
        assert result[:4] == (0.0, 0.0, 1.0, 1.0)

    def test_min_width_full(self):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "0"), ("crop_y", "0"),
                       ("crop_w", "0.04"), ("crop_h", "0.5")])
        result = crop_rect(d, "crop")
        assert result[:4] == (0.0, 0.0, 1.0, 1.0)

    def test_min_height_full(self):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "0"), ("crop_y", "0"),
                       ("crop_w", "0.5"), ("crop_h", "0.03")])
        result = crop_rect(d, "crop")
        assert result[:4] == (0.0, 0.0, 1.0, 1.0)

    def test_x_plus_w_clamp(self):
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "0.8"), ("crop_y", "0"),
                       ("crop_w", "0.5"), ("crop_h", "0.5")])
        result = crop_rect(d, "crop")
        assert result[2] <= 0.2  # 1.0 - 0.8
        assert result[:4] == (0.8, 0.0, 0.2, 0.5)

    def test_nan_gives_full_frame(self):
        """NaN проходит float(), но не < 0.0 / > 1.0 — math.isfinite отсекает его."""
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        d = MultiDict([("crop_x", "nan"), ("crop_y", "0.5"),
                       ("crop_w", "0.5"), ("crop_h", "0.5")])
        result = crop_rect(d, "crop")
        assert result[:4] == (0.0, 0.0, 1.0, 1.0), f"NaN x должен дать полный кадр, получили {result}"

    def test_inf_gives_full_frame(self):
        """inf/+inf/-inf отсекаются проверкой value > 1.0."""
        from filarmonia.admin.common import crop_rect
        from werkzeug.datastructures import MultiDict

        for val in ("inf", "-inf", "+inf"):
            d = MultiDict([("crop_x", val), ("crop_y", "0.5"),
                           ("crop_w", "0.5"), ("crop_h", "0.5")])
            result = crop_rect(d, "crop")
            assert result[:4] == (0.0, 0.0, 1.0, 1.0), f"{val} x должен дать полный кадр, получили {result}"


# ==================== 4. crop_is_set / crop_tag / crop_box ====================

class TestCropHelpers:
    def test_crop_is_set_normal(self):
        from filarmonia import utils

        assert utils.crop_is_set((0.1, 0.2, 0.5, 0.6)) is True
        assert utils.crop_is_set((0.0, 0.0, 0.99, 0.99)) is True

    def test_crop_is_set_full(self):
        from filarmonia import utils

        assert utils.crop_is_set((0.0, 0.0, 1.0, 1.0)) is False
        assert utils.crop_is_set((0.0, 0.0, 0.999, 1.0)) is False

    def test_crop_is_set_none_nan(self):
        from filarmonia import utils

        assert utils.crop_is_set(None) is False
        assert utils.crop_is_set((None, 0, 1, 1)) is False
        assert utils.crop_is_set((float("nan"), 0, 1, 1)) is False

    def test_crop_tag_empty_for_full(self):
        from filarmonia import utils

        assert utils.crop_tag((0.0, 0.0, 1.0, 1.0)) == ""
        assert utils.crop_tag(None) == ""

    def test_crop_tag_non_empty(self):
        from filarmonia import utils

        tag = utils.crop_tag((0.1, 0.2, 0.5, 0.6))
        assert len(tag) == 6
        assert all(c in "0123456789abcdef" for c in tag)

    def test_crop_tag_deterministic(self):
        from filarmonia import utils

        rect = (0.1234, 0.5678, 0.3333, 0.7777)
        assert utils.crop_tag(rect) == utils.crop_tag(rect)

    def test_crop_box_returns_none_full(self):
        from filarmonia import utils

        assert utils.crop_box((0.0, 0.0, 1.0, 1.0), 800, 600) is None

    def test_crop_box_returns_tuple(self):
        from filarmonia import utils

        box = utils.crop_box((0.0, 0.0, 0.5, 0.5), 800, 600)
        assert box is not None
        l, t, r, b = box
        assert l == 0 and t == 0
        assert r == 400 and b == 300


# ==================== 5. Сохранение события ====================

class TestEventCropSave:
    def test_event_form_saves_cover_crop(self, app, admin):
        """POST с cover_crop_x=0.1 и т.д. сохраняет кадр в БД и пересобирает копии."""
        # Создаём событие с cover, затем правим кадр
        create_event(admin, cover=(png(), "c.png"))
        with app.app_context():
            ev = Event.query.first()
            ev_id, ev_title = ev.id, ev.title

        # Патчим rebuild_crop: проверяем, что при смене кадра он вызван
        with patch("filarmonia.admin.events.rebuild_crop") as mock_rebuild:
            # POST с кадром и без новой загрузки cover
            r = admin.post(f"/admin/events/{ev_id}", data={
                "title": ev_title, "starts_at": "2030-12-31T19:00",
                "age_limit": "6+", "is_published": "1", "show_media": "1",
                "cover_crop_x": "0.15", "cover_crop_y": "0.25",
                "cover_crop_w": "0.6", "cover_crop_h": "0.7",
                "cover_crop_ratio": "16:9",
            }, follow_redirects=True)
            assert r.status_code == 200
            mock_rebuild.assert_called_once()
            # Пересборка идёт по файлу cover и новому кадру (x, y, w, h, ratio)
            name_arg, rect_arg = mock_rebuild.call_args[0]
            assert name_arg == ev_cover_name(app, ev_id)
            assert rect_arg[:4] == (0.15, 0.25, 0.6, 0.7)

        with app.app_context():
            ev = db.session.get(Event, ev_id)
            assert (ev.cover_crop_x, ev.cover_crop_y, ev.cover_crop_w, ev.cover_crop_h) == (
                0.15, 0.25, 0.6, 0.7)
            assert ev.cover_crop_ratio == "16:9"
            assert ev.cover_has_crop is True
            assert len(ev.cover_crop_tag) == 6
            # card_crop отдаёт кадр обложки
            assert ev.card_crop[:4] == (0.15, 0.25, 0.6, 0.7)

    def test_event_no_rebuild_when_crop_unchanged(self, app, admin):
        """При неизменном кадре rebuild_variants НЕ вызывается."""
        # Патчим events.py, а не common.py: events.py импортирует rebuild_crop напрямую
        with patch("filarmonia.admin.events.rebuild_crop") as mock_rebuild:
            create_event(admin, cover=(png(), "c.png"))
            with app.app_context():
                ev_id = Event.query.first().id

            # Кадр уже (0,0,1,1) — полный, отправляем тот же
            admin.post(f"/admin/events/{ev_id}", data={
                "title": "Тестовый концерт", "starts_at": "2030-12-31T19:00",
                "age_limit": "6+", "is_published": "1", "show_media": "1",
                "cover_crop_x": "0.0", "cover_crop_y": "0.0",
                "cover_crop_w": "1.0", "cover_crop_h": "1.0",
            }, follow_redirects=True)
            mock_rebuild.assert_not_called()


# ==================== 6. Маршрут media_crop ====================

class TestMediaCropRoute:
    def _add_photo(self, admin, event_id):
        return admin.post("/admin/media/add", data={
            "owner": "event", "owner_id": str(event_id),
            "kind": "photo", "file": (png(), "m.png"),
        }, content_type="multipart/form-data", follow_redirects=True)

    def test_anonymous_gets_redirect(self, app):
        """Аноним не получает доступ: редирект на логин (проектный контракт login_required)."""
        client = app.test_client()
        r = client.post(f"/admin/media/1/crop")
        assert r.status_code == 302
        assert "/admin/login" in r.headers.get("Location", "")

    def test_editor_returns_ok_json(self, app, editor):
        """Редактор сохраняет кадр и получает JSON {ok, tag}."""
        from filarmonia import utils

        # Сначала создаём событие и добавляем фото
        data = {"title": "Тест", "starts_at": "2030-12-31T19:00",
                "age_limit": "6+", "is_published": "1", "show_media": "1"}
        editor.post("/admin/events/new", data=data,
                    content_type="multipart/form-data", follow_redirects=True)
        with app.app_context():
            ev_id = Event.query.first().id
        r = self._add_photo(editor, ev_id)
        with app.app_context():
            media_id = MediaItem.query.first().id

        # POST кадра
        r = editor.post(f"/admin/media/{media_id}/crop", data={
            "crop_x": "0.1", "crop_y": "0.2",
            "crop_w": "0.5", "crop_h": "0.6",
            "crop_ratio": "4:3",
        }, content_type="multipart/form-data")
        assert r.status_code == 200
        j = r.get_json()
        assert j["ok"] is True
        assert len(j["tag"]) == 6  # hex-тег
        with app.app_context():
            m = db.session.get(MediaItem, media_id)
            assert m is not None
            assert m.crop_x == 0.1
            assert m.crop_y == 0.2
            assert m.crop_w == 0.5
            assert m.crop_h == 0.6
            assert m.crop_ratio == "4:3"

    def test_action_log_populated(self, app, editor):
        """POST кадра пополняет ActionLog."""
        from filarmonia import utils
        from filarmonia.models import ActionLog

        data = {"title": "Тест-журнал", "starts_at": "2030-12-31T19:00",
                "age_limit": "6+", "is_published": "1", "show_media": "1"}
        editor.post("/admin/events/new", data=data,
                    content_type="multipart/form-data", follow_redirects=True)
        with app.app_context():
            ev_id = Event.query.first().id
        self._add_photo(editor, ev_id)
        with app.app_context():
            media_id = MediaItem.query.first().id

        with app.app_context():
            log_before = ActionLog.query.filter_by(object_type="media", object_id=media_id).count()

        editor.post(f"/admin/media/{media_id}/crop", data={
            "crop_x": "0.1", "crop_y": "0.2",
            "crop_w": "0.5", "crop_h": "0.6",
        }, content_type="multipart/form-data")

        with app.app_context():
            log_after = ActionLog.query.filter_by(object_type="media", object_id=media_id).count()
            assert log_after > log_before


# ==================== 7. unused_uploads ====================

class TestUnusedUploadsCrop:
    def test_crop_variants_not_marked_unused(self, app):
        """Кроп-вариант (<base>-<hex6>-400w.webp) считается занятым, если оригинал есть в базе."""
        from filarmonia import maintenance, utils

        with app.app_context():
            # Создаём новость с картинкой
            n = News(title="Кроп-тест", slug="crop-test", image="crop-test.png",
                     is_published=True, show_media=True)
            db.session.add(n)
            db.session.commit()

            # Создаём fake-оригинал и кроп-варианты в каталоге загрузок
            folder = app.config["UPLOAD_FOLDER"]
            os.makedirs(folder, exist_ok=True)
            orig = os.path.join(folder, "crop-test.png")
            # Мини-PNG 60x80
            from PIL import Image
            Image.new("RGB", (60, 80), (255, 0, 0)).save(orig, "PNG")

            tag = "a1b2c3"
            for w in utils.VARIANT_WIDTHS:
                vpath = os.path.join(folder, utils.variant_name("crop-test.png", w, tag))
                Image.new("RGB", (400, 300), (0, 255, 0)).save(vpath, "WEBP")

            unused = maintenance.unused_uploads(app)
            # Оригиналы и обычные копии не должны быть в unused (но оригинал может быть,
            # если его нет в referenced_uploads — он есть через News.image)
            for w in utils.VARIANT_WIDTHS:
                vname = utils.variant_name("crop-test.png", w, tag)
                assert vname not in unused, f"{vname} помечен неиспользуемым"

    def test_make_variants_crop_produces_tagged_files(self, app):
        """С кропом make_variants создаёт файлы с тегом, srcset(url, tag) их содержит."""
        from filarmonia import utils

        with app.app_context():
            folder = app.config["UPLOAD_FOLDER"]
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "crop-img.png")
            from PIL import Image
            # Кадр обязан остаться крупнее самой широкой копии, иначе make_variants
            # не делает копию шире оригинала (прежнее поведение, оно здесь верно)
            Image.new("RGB", (2400, 1800), (255, 0, 0)).save(path, "PNG")

            # Кадр 90 % ширины и 45 % высоты: пропорция кадра (2160×810) отличается
            # от пропорции файла (2400×1800), так что обрез виден в размерах копий
            box = utils.crop_box((0.05, 0.05, 0.9, 0.45), 2400, 1800)
            tag = utils.crop_tag((0.05, 0.05, 0.9, 0.45))
            assert len(tag) == 6 and tag != ""

            made = utils.make_variants(path, crop=box, tag=tag)
            assert made > 0

            # Файлы с тегом существуют
            for w in utils.VARIANT_WIDTHS:
                vpath = os.path.join(folder, utils.variant_name("crop-img.png", w, tag))
                assert os.path.isfile(vpath), f"{vpath} не создан"

            # srcset с тегом содержит все копии
            ss = utils.srcset("/static/uploads/crop-img.png", tag)
            for w in utils.VARIANT_WIDTHS:
                assert utils.variant_name("crop-img.png", w, tag) in ss

            # srcset без тега пустой (файлов без тега нет)
            assert utils.srcset("/static/uploads/crop-img.png", "") == ""

            # Копия обрезана именно кадром: кадре 2160×810, 400w = (400, 150),
            # а не (400, 300) как у полного кадра
            with Image.open(os.path.join(folder, utils.variant_name("crop-img.png", 400, tag))) as copy:
                assert copy.size == (400, 150), copy.size

    def test_srcset_with_crop_excludes_full_original(self, app):
        """При кадре srcset НЕ должен включать не кадрированный оригинал.

        Иначе на широком экране браузер возьмёт полный оригинал (1920w) вместо
        кадрированной копии, и пользователь увидит прежнее фото целиком — «кадр
        не применился». Проверка на узком кадре: оригинал шире кадра, и без
        исправления он бы попал в srcset."""
        from PIL import Image

        from filarmonia import utils

        with app.app_context():
            folder = app.config["UPLOAD_FOLDER"]
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "narrow.png")
            Image.new("RGB", (1920, 1080), (200, 0, 0)).save(path, "PNG")

            # Кадр 50 % ширины → 960 px, копии 1200/1600/1920 не создаются
            rect = (0.1, 0.2, 0.5, 0.4)
            box = utils.crop_box(rect, 1920, 1080)
            tag = utils.crop_tag(rect)
            utils.make_variants(path, crop=box, tag=tag)

            ss = utils.srcset("/static/uploads/narrow.png", tag)
            assert ss, "srcset пустой — копии не найдены"
            # Кадрированные копии на месте
            assert utils.variant_name("narrow.png", 400, tag) in ss
            assert utils.variant_name("narrow.png", 800, tag) in ss
            # Полный оригинал НЕ в srcset при кадре
            assert "narrow.png 1920w" not in ss, f"оригинал попал в srcset при кадре: {ss}"
            assert f"{utils.UPLOADS_PREFIX}narrow.png " not in ss, f"оригинал в srcset: {ss}"

    def test_image_size_with_crop(self, app):
        """image_size(url, crop) возвращает размеры кадра, а не оригинала."""
        from filarmonia import utils

        with app.app_context():
            folder = app.config["UPLOAD_FOLDER"]
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "img.png")
            from PIL import Image
            Image.new("RGB", (800, 600), (255, 0, 0)).save(path, "PNG")

            # Без кадра — размер оригинала
            assert utils.image_size("/static/uploads/img.png") == (800, 600)

            # С кадром 50%×50%
            crop_rect = (0.25, 0.25, 0.5, 0.5)
            size = utils.image_size("/static/uploads/img.png", crop=crop_rect)
            assert size == (400, 300)

            # Полный кадр — без изменений
            full = (0.0, 0.0, 1.0, 1.0)
            assert utils.image_size("/static/uploads/img.png", crop=full) == (800, 600)


# ==================== 8. UI пикера кадра ====================

def _admin_client(app):
    """Клиент, вошедший администратором (учётка из conftest)."""
    client = app.test_client()
    login(client)
    return client


def _event_with_cover(client):
    """Создаёт событие с загруженными обложкой и афишей, возвращает его id.

    Пикер кадра рендерится только когда у записи есть картинка (нет файла —
    нечего кадрировать), поэтому для проверки разметки нужны cover и poster.
    """
    import re

    resp = create_event(client, cover=(png(), "cover.png"), poster=(png(), "poster.png"))
    loc = resp.request.url if resp.request else ""
    m = re.search(r"/admin/events/(\d+)", loc)
    if not m:
        m = re.search(r"/admin/events/(\d+)", resp.get_data(as_text=True))
    return m.group(1) if m else None


def test_crop_fields_tracked_in_event_form(app):
    """Поля кадра скрыты, но помечены data-track: иначе перетаскивание рамки не
    делает форму «грязной» и кнопка «Сохранить» остаётся заблокированной.
    Афиша (poster_crop) в панели не кадрируется — пикер убран из формы."""
    client = _admin_client(app)
    eid = _event_with_cover(client)
    assert eid, "не удалось создать событие с обложкой"
    html = client.get(f"/admin/events/{eid}").get_data(as_text=True)
    assert "data-crop" in html, "у события с обложкой не рендерится пикер кадра"
    # Только cover_crop — poster_crop убран из формы
    for part in ("x", "y", "w", "h", "ratio"):
        field = f'cover_crop_{part}'
        idx = html.find(f'name="{field}"')
        assert idx != -1, f"в форме события нет поля {field}"
        tag = html[idx:idx + 250]
        assert "data-track" in tag, f"поле {field} без data-track — изменение не сохраняется"
    # poster_crop полей быть не должно
    assert "poster_crop_" not in html, "poster_crop должен быть убран из формы"


def test_crop_picker_starts_full_frame(app):
    """Новый кадр (после загрузки файла): рамка = весь кадр (0/0/1/1), активен пресет
    шаблона («16:10» для cover) — это нормально, т.к. дефолтный ratio приходит из
    event_form.html; поле w/h содержат единицы, x/y нули."""
    client = _admin_client(app)
    eid = _event_with_cover(client)
    assert eid, "не удалось создать событие с обложкой"
    html = client.get(f"/admin/events/{eid}").get_data(as_text=True)
    box_start = html.find('class="crop" data-crop')
    assert box_start != -1, "на форме нет ни одного пикера кадра"
    block = html[box_start:html.find("</form>", box_start)]
    # Рамка = весь кадр
    for part, want in (("x", 'value="0.0000"'), ("y", 'value="0.0000"'),
                       ("w", 'value="1.0000"'), ("h", 'value="1.0000"')):
        idx = block.find(f'data-crop-field="{part}"')
        assert idx != -1, f"нет поля {part}"
        tag = block[block.rfind("<input", 0, idx):idx + 60]
        assert want in tag, f"{part}: ждали {want} в теге {tag!r}"
    # Пропорция — дефолт шаблона 16:10 для cover (у афиши пикера больше нет)
    r_idx = block.find('data-crop-field="ratio"')
    assert r_idx != -1, "нет поля ratio"
    r_tag = block[block.rfind("<input", 0, r_idx):r_idx + 80]
    assert 'value="16:10"' in r_tag, f"у cover ожидается пресет 16:10, тег {r_tag!r}"
    # Активен именно пресет 16:10 (а не full)
    btn_idx = block.find('data-crop-ratio="16:10"')
    assert btn_idx != -1, "нет кнопки 16:10"
    btn_tag = block[block.rfind("<button", 0, btn_idx):btn_idx + 50]
    assert "is-active" in btn_tag, f"при значении ratio=16:10 должна быть подсвечена кнопка 16:10, тег {btn_tag!r}"


def test_crop_free_saved_shows_free_active(app):
    """Пользователь поставил свободную рамку и сохранил — после перезагрузки
    страницы активен «Свободно», а не дефолт шаблона. Иначе кажется что кадр
    не сохранился (рамка верная, но подсветка врёт)."""
    import re

    client = _admin_client(app)
    eid = _event_with_cover(client)
    resp = client.post(f"/admin/events/{eid}", data={
        "title": "Концерт", "starts_at": "2030-12-31T19:00", "is_published": "1",
        "cover_crop_x": "0.1", "cover_crop_y": "0.2",
        "cover_crop_w": "0.5", "cover_crop_h": "0.4", "cover_crop_ratio": "",
    }, follow_redirects=True)
    html = resp.get_data(as_text=True)
    box_start = html.find('class="crop" data-crop')
    assert box_start != -1, "после сохранения нет пикера кадра"
    block = html[box_start:html.find("</form>", box_start)]
    # Рамка сохранилась в полях
    idx = block.find('data-crop-field="x"')
    tag = block[block.rfind("<input", 0, idx):idx + 60]
    assert 'value="0.1000"' in tag, f"x должен сохраниться: {tag!r}"
    # Подсвечен «Свободно»
    free_idx = block.find('data-crop-ratio="free"')
    assert free_idx != -1, "нет кнопки «Свободно»"
    free_tag = block[block.rfind("<button", 0, free_idx):free_idx + 60]
    assert "is-active" in free_tag, \
        f"после сохранения свободного кадра активен «Свободно», тег {free_tag!r}"


# ==================== 8. Текущая афиша/обложка в форме события ====================


def test_event_form_shows_current_poster_preview(app):
    """Афиша и обложка имеют отдельные меню и скрытые признаки удаления."""
    client = _admin_client(app)
    eid = _event_with_cover(client)
    html = client.get(f"/admin/events/{eid}").get_data(as_text=True)
    _assert_image_menu(html, "poster_remove")
    _assert_image_menu(html, "cover_remove")
    assert html.count("data-image-control") == 2
    assert html.count("data-image-crop-toggle") == 1
    # Превью афиши ссылается на загруженный файл
    with app.app_context():
        poster = db.session.get(Event, int(eid)).poster
    assert f"/static/uploads/{poster}" in html, "в форме нет картинки текущей афиши"


def test_poster_remove_checkbox_clears_and_deletes_file(app):
    """Отметка «Удалить афишу» без нового файла очищает поле и помечает файл на удаление."""
    client = _admin_client(app)
    eid = _event_with_cover(client)
    with app.app_context():
        old_poster = db.session.get(Event, int(eid)).poster
    resp = client.post(f"/admin/events/{eid}", data={
        "title": "Концерт", "starts_at": "2030-12-31T19:00", "is_published": "1",
        "poster_remove": "1",
    }, content_type="multipart/form-data", follow_redirects=True)
    assert resp.status_code == 200
    with app.app_context():
        assert db.session.get(Event, int(eid)).poster == ""
    assert not os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], old_poster)), \
        "файл удалённой афиши остался на диске"
    # После удаления превью и чекбокс исчезают
    html = client.get(f"/admin/events/{eid}").get_data(as_text=True)
    assert 'name="poster_remove"' not in html, "после удаления чекбокс афиши остался"


def test_new_poster_beats_remove_checkbox(app):
    """Одновременно «удалить» и новый файл: побеждает новый файл — замена, не потеря."""
    client = _admin_client(app)
    eid = _event_with_cover(client)
    with app.app_context():
        old_poster = db.session.get(Event, int(eid)).poster
    client.post(f"/admin/events/{eid}", data={
        "title": "Концерт", "starts_at": "2030-12-31T19:00", "is_published": "1",
        "poster_remove": "1", "poster": (png(), "new-poster.png"),
    }, content_type="multipart/form-data", follow_redirects=True)
    with app.app_context():
        ev = db.session.get(Event, int(eid))
        assert ev.poster and ev.poster != old_poster, "новый файл не встал вместо афиши"
    assert not os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], old_poster))


def test_cover_remove_keeps_crop_fields_valid(app):
    """Удаление обложки не ломает сохранение: кадр сбрасывается, превью исчезает."""
    client = _admin_client(app)
    eid = _event_with_cover(client)
    with app.app_context():
        old_cover = db.session.get(Event, int(eid)).cover
    resp = client.post(f"/admin/events/{eid}", data={
        "title": "Концерт", "starts_at": "2030-12-31T19:00", "is_published": "1",
        "cover_remove": "1",
        "cover_crop_x": "0.1", "cover_crop_y": "0.2",
        "cover_crop_w": "0.5", "cover_crop_h": "0.4", "cover_crop_ratio": "",
    }, content_type="multipart/form-data", follow_redirects=True)
    assert resp.status_code == 200
    with app.app_context():
        ev = db.session.get(Event, int(eid))
        assert ev.cover == ""
        assert ev.cover_crop_w == 1.0 and ev.cover_crop_h == 1.0, \
            "при удалении обложки кадр обязан сброситься в полный"
    assert not os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], old_cover))


# ==================== 9. Удаление обложки новости и логотипа коллектива ====================

def _news_with_image(app, client) -> int:
    """Создаёт новость с загруженной обложкой, возвращает её id."""
    client.post("/admin/news/new", data={"title": "Новость с фото", "is_published": "1",
                                         "image": (png(), "news.png")},
                content_type="multipart/form-data", follow_redirects=True)
    with app.app_context():
        return News.query.filter_by(title="Новость с фото").first().id


def _collective_with_logo(app, client) -> int:
    """Создаёт коллектив с логотипом, возвращает его id."""
    client.post("/admin/collectives/new", data={"name": "Хор с логотипом", "is_published": "1",
                                                "logo": (png(), "logo.png")},
                content_type="multipart/form-data", follow_redirects=True)
    with app.app_context():
        return Collective.query.filter_by(name="Хор с логотипом").first().id


def _assert_image_menu(html, remove_field):
    assert "data-image-preview" in html
    assert "data-image-menu-toggle" in html
    assert "data-image-replace" in html
    assert "data-image-remove" in html
    assert "data-image-undo" in html
    tag = re.search(rf'<input\b[^>]*\bname="{remove_field}"[^>]*>', html)
    assert tag, f"нет поля {remove_field}"
    assert re.search(r'\bdata-image-remove-field\b|\btype="hidden"',
                     html[html.rfind("<", 0, tag.start()):tag.end()])


def test_news_form_shows_cover_menu(app):
    """В форме новости видно текущую обложку и меню её изменения."""
    client = _admin_client(app)
    nid = _news_with_image(app, client)
    html = client.get(f"/admin/news/{nid}").get_data(as_text=True)
    _assert_image_menu(html, "image_remove")


def test_news_image_remove_clears_and_deletes_file(app):
    """Отметка «Удалить обложку» без нового файла очищает поле и удаляет файл."""
    client = _admin_client(app)
    nid = _news_with_image(app, client)
    with app.app_context():
        old_image = db.session.get(News, nid).image
    resp = client.post(f"/admin/news/{nid}", data={"title": "Новость с фото", "is_published": "1",
                                                   "image_remove": "1"},
                       content_type="multipart/form-data", follow_redirects=True)
    assert resp.status_code == 200
    with app.app_context():
        assert db.session.get(News, nid).image == ""
    assert not os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], old_image)), \
        "файл удалённой обложки остался на диске"
    html = client.get(f"/admin/news/{nid}").get_data(as_text=True)
    assert 'name="image_remove"' not in html, "после удаления чекбокс обложки остался"


def test_news_new_image_beats_remove_checkbox(app):
    """Одновременно «удалить» и новый файл: побеждает новый файл — замена, не потеря."""
    client = _admin_client(app)
    nid = _news_with_image(app, client)
    with app.app_context():
        old_image = db.session.get(News, nid).image
    client.post(f"/admin/news/{nid}", data={"title": "Новость с фото", "is_published": "1",
                                            "image_remove": "1", "image": (png(), "new-news.png")},
                content_type="multipart/form-data", follow_redirects=True)
    with app.app_context():
        news = db.session.get(News, nid)
        assert news.image and news.image != old_image, "новый файл не встал вместо обложки"
    assert not os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], old_image))


def test_collective_form_shows_logo_menu(app):
    """В форме коллектива видно логотип и меню его изменения."""
    client = _admin_client(app)
    cid = _collective_with_logo(app, client)
    html = client.get(f"/admin/collectives/{cid}").get_data(as_text=True)
    _assert_image_menu(html, "logo_remove")
    assert "logo-delete" not in html, "осталась отдельная кнопка удаления логотипа"


@pytest.mark.parametrize("section, labels", [
    ("events", ("Добавить обложку", "Добавить афишу")),
    ("news", ("Добавить обложку",)),
    ("collectives", ("Добавить логотип",)),
])
def test_empty_image_controls_offer_upload(admin, section, labels):
    html = text(admin.get(f"/admin/{section}/new"))
    assert html.count("data-image-control") == len(labels)
    assert html.count("data-image-replace") == len(labels)
    assert all(label in html for label in labels)
    assert "data-image-menu-toggle" not in html
    assert "data-image-remove-field" not in html


def test_collective_logo_remove_clears_and_deletes_file(app):
    """Отметка «Удалить логотип» без нового файла очищает поле и удаляет файл."""
    client = _admin_client(app)
    cid = _collective_with_logo(app, client)
    with app.app_context():
        old_logo = db.session.get(Collective, cid).logo
    resp = client.post(f"/admin/collectives/{cid}", data={"name": "Хор с логотипом",
                                                          "is_published": "1", "logo_remove": "1"},
                       content_type="multipart/form-data", follow_redirects=True)
    assert resp.status_code == 200
    with app.app_context():
        assert db.session.get(Collective, cid).logo == ""
    assert not os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], old_logo)), \
        "файл удалённого логотипа остался на диске"
    html = client.get(f"/admin/collectives/{cid}").get_data(as_text=True)
    assert 'name="logo_remove"' not in html, "после удаления чекбокс логотипа остался"


def test_collective_new_logo_beats_remove_checkbox(app):
    """Одновременно «удалить» и новый файл: побеждает новый файл — замена, не потеря."""
    client = _admin_client(app)
    cid = _collective_with_logo(app, client)
    with app.app_context():
        old_logo = db.session.get(Collective, cid).logo
    client.post(f"/admin/collectives/{cid}", data={"name": "Хор с логотипом", "is_published": "1",
                                                   "logo_remove": "1", "logo": (png(), "new-logo.png")},
                content_type="multipart/form-data", follow_redirects=True)
    with app.app_context():
        coll = db.session.get(Collective, cid)
        assert coll.logo and coll.logo != old_logo, "новый файл не встал вместо логотипа"
    assert not os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], old_logo))
