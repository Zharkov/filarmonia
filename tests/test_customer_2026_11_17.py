"""Тесты на правки заказчика 2026-11-17.

Покрывают: миграции 0020/0021/0022, размер баннеров, точку фокуса картинок,
подзаголовки разделов админки, льготы по умолчанию, «Исполнителей» в строке
афиши и структуру страницы события.
"""
import importlib.util
import sqlite3
from pathlib import Path

from conftest import create_event, login, png, text

from filarmonia import create_app, migrate
from filarmonia.models import Banner, Collective, db, Event, News, Setting

ROOT = Path(__file__).resolve().parent.parent
VERSIONS = ROOT / "migrations" / "versions"

# Ревизии цепочки 0019 → 0020 → 0021 → 0022 → 0023
REV_0019 = "a1b2c3d4e5f6"
REV_0020 = "d6f0a3b4c520"
REV_0021 = "e7a1b2c3d431"
REV_0022 = "f8c3d5e7b921"
REV_0023 = "a9e4c2f7b038"
REV_0024 = "b1f6d8a2c459"
REV_0025 = "c2a7e9b3d460"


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


# ==================== 1. Цепочка ревизий 0019 → 0022 ====================

def test_revision_chain_0019_to_0022():
    """Миграции 0020/0021/0022 идут строго одна за другой; голова — 0023."""
    m20 = _load_migration("0020_banner_size.py")
    m21 = _load_migration("0021_image_focal.py")
    m22 = _load_migration("0022_admin_subtitles.py")
    m23 = _load_migration("0023_image_crop.py")
    assert m20.revision == REV_0020 and m20.down_revision == REV_0019
    assert m21.revision == REV_0021 and m21.down_revision == REV_0020
    assert m22.revision == REV_0022 and m22.down_revision == REV_0021
    assert m23.revision == REV_0023 and m23.down_revision == REV_0022
    # 0024 — poster_crop у событий: идёт после 0023.
    children_0023 = []
    for f in VERSIONS.glob("*.py"):
        mod = _load_migration(f.name)
        if getattr(mod, "down_revision", None) == REV_0023:
            children_0023.append(f.name)
    assert children_0023 == ["0024_poster_crop.py"], f"у 0023 должен быть потомок 0024, найдено: {children_0023}"
    # 0025 — афишу перестали кадрировать, poster_crop_* убраны: идёт после 0024, потомков нет.
    children_0024 = []
    for f in VERSIONS.glob("*.py"):
        mod = _load_migration(f.name)
        if getattr(mod, "down_revision", None) == REV_0024:
            children_0024.append(f.name)
        assert getattr(mod, "down_revision", None) != REV_0025, f"{f.name} висячая ветка от 0025"
    assert children_0024 == ["0025_drop_poster_crop.py"], \
        f"у 0024 должен быть потомок 0025, найдено: {children_0024}"


def test_migration_0020_banner_columns_and_defaults(tmp_path):
    """0020: добавляет banners.aspect_ratio='' и display_mode='cover'; существующий
    баннер получает cover; downgrade убирает колонки; повторный upgrade идемпотентен."""
    app, command, cfg, path = _migration_env(tmp_path)
    command.upgrade(cfg, REV_0019)
    assert "aspect_ratio" not in _columns(path, "banners")
    # Существующий баннер (без новых колонок)
    con = sqlite3.connect(path)
    con.execute("insert into banners(title,image,url,place,sort,is_published) "
                "values('Партнёр','','https://x.example','partners',10,1)")
    con.commit()
    con.close()

    command.upgrade(cfg, "head")
    cols = _columns(path, "banners")
    assert "aspect_ratio" in cols and "display_mode" in cols
    con = sqlite3.connect(path)
    row = con.execute("select aspect_ratio, display_mode from banners").fetchone()
    con.close()
    assert row == ("", "cover"), row  # существующие баннеры → cover, ratio пустой

    command.downgrade(cfg, REV_0019)
    assert "aspect_ratio" not in _columns(path, "banners")
    command.upgrade(cfg, "head")  # повторный upgrade без ошибок
    assert "aspect_ratio" in _columns(path, "banners")


def test_migration_0021_focal_columns(tmp_path):
    """0021: focal-колонки в events/news/collectives/media_items, 0.5 по умолчанию
    и для существующих строк; downgrade откатывает; повторный upgrade идемпотентен."""
    app, command, cfg, path = _migration_env(tmp_path)
    command.upgrade(cfg, REV_0020)
    assert "focal_x" not in _columns(path, "news")
    # Существующие записи до появления колонок (show_media — NOT NULL без default)
    con = sqlite3.connect(path)
    con.execute("insert into news(title,slug,is_published,show_media) values('Н','n',1,1)")
    con.execute("insert into collectives(name,slug,is_published) values('О','o',1)")
    con.commit()
    con.close()

    command.upgrade(cfg, "head")
    assert {"poster_fx", "poster_fy", "cover_fx", "cover_fy"} <= set(_columns(path, "events"))
    for table in ("news", "collectives", "media_items"):
        assert {"focal_x", "focal_y"} <= set(_columns(path, table)), table
    con = sqlite3.connect(path)
    assert con.execute("select focal_x, focal_y from news").fetchone() == (0.5, 0.5)
    assert con.execute("select focal_x, focal_y from collectives").fetchone() == (0.5, 0.5)
    con.close()

    command.downgrade(cfg, REV_0020)
    assert "focal_x" not in _columns(path, "news")
    command.upgrade(cfg, "head")
    assert "focal_x" in _columns(path, "news")


def test_migration_0022_subtitles_rows(tmp_path):
    """0022: 15 строк subtitle_admin_* в группе «Подзаголовки админки»; downgrade
    удаляет их; повторный upgrade возвращает; значение редактора не затирается."""
    app, command, cfg, path = _migration_env(tmp_path)
    command.upgrade(cfg, REV_0021)

    def rows():
        con = sqlite3.connect(path)
        try:
            return con.execute("select count(*) from settings where key like 'subtitle_admin_%'").fetchone()[0]
        finally:
            con.close()

    assert rows() == 0
    command.upgrade(cfg, "head")
    assert rows() == 15
    con = sqlite3.connect(path)
    grp = con.execute("select distinct \"group\", kind from settings "
                      "where key like 'subtitle_admin_%'").fetchall()
    assert grp == [("Подзаголовки админки", "text")], grp
    con.close()

    command.downgrade(cfg, REV_0021)
    assert rows() == 0
    command.upgrade(cfg, "head")
    assert rows() == 15


def test_migration_0022_keeps_editor_value(tmp_path):
    """insert-if-missing: редакторский подзаголовок после накатки остаётся."""
    app, command, cfg, path = _migration_env(tmp_path)
    command.upgrade(cfg, REV_0021)
    con = sqlite3.connect(path)
    con.execute("insert into settings(key,value,title,\"group\",kind) values("
                "'subtitle_admin_events','Текст редактора','','Подзаголовки админки','text')")
    con.commit()
    con.close()
    command.upgrade(cfg, "head")
    con = sqlite3.connect(path)
    val = con.execute("select value from settings where key='subtitle_admin_events'").fetchone()[0]
    con.close()
    assert val == "Текст редактора"


# ==================== 2. Баннеры: форма и рендер ленты ====================

def _save_banner(admin, **fields):
    data = {"title": "Партнёр", "url": "https://x.example", "place": "partners",
            "sort": "10", "is_published": "1", "image": (png(), "b.png")}
    data.update(fields)
    return admin.post("/admin/banners", data=data, content_type="multipart/form-data",
                      follow_redirects=True)


def test_banner_form_saves_ratio_and_mode(app, admin):
    _save_banner(admin, aspect_ratio="16:9", display_mode="contain")
    with app.app_context():
        b = Banner.query.first()
        assert b.aspect_ratio == "16:9" and b.display_mode == "contain"


def test_banner_form_rejects_bad_ratio(app, admin):
    """«16x9» и «abc» — не соотношение: баннер не сохраняется, flash с подсказкой."""
    r = _save_banner(admin, aspect_ratio="16x9")
    assert "Соотношение сторон" in text(r)
    with app.app_context():
        from filarmonia.models import Banner
        assert Banner.query.count() == 0
    r = _save_banner(admin, aspect_ratio="abc")
    assert "Соотношение сторон" in text(r)
    with app.app_context():
        from filarmonia.models import Banner
        assert Banner.query.count() == 0


def test_banner_form_empty_ratio_and_unknown_mode(app, admin):
    """Пустой ratio сохраняется как есть; неизвестный display_mode → cover."""
    _save_banner(admin, aspect_ratio="", display_mode="stretch")
    with app.app_context():
        from filarmonia.models import Banner
        b = Banner.query.first()
        assert b.aspect_ratio == "" and b.display_mode == "cover"


def test_home_renders_banner_ratio_and_object_fit(app, admin):
    _save_banner(admin, aspect_ratio="16:9", display_mode="contain")
    html = text(admin.get("/"))
    assert "partners__tile--ratio" in html
    assert "aspect-ratio: 16/9" in html
    assert "fit-contain" in html


def test_home_banner_without_ratio_prev_behavior(app, admin):
    """Пустой aspect_ratio: плитка ленты без aspect-ratio и без object-fit — прежнее поведение."""
    _save_banner(admin, aspect_ratio="", display_mode="cover")
    html = text(admin.get("/"))
    assert "partners__tile--ratio" not in html
    assert "aspect-ratio: 16/9" not in html


# ==================== 3. Точка фокуса ====================

def test_focal_pair_helper_clamps_and_defaults():
    """Сам хелпер работает: clamp в [0;1], центр при мусоре. Формы обязаны его звать."""
    from werkzeug.datastructures import MultiDict

    from filarmonia.admin.common import focal_pair
    assert focal_pair(MultiDict({"focal_x": "0.2", "focal_y": "0.8"})) == (0.2, 0.8)
    assert focal_pair(MultiDict({"focal_x": "2", "focal_y": "-1"})) == (1.0, 0.0)
    assert focal_pair(MultiDict({"focal_x": "abc"})) == (0.5, 0.5)
    assert focal_pair(MultiDict({})) == (0.5, 0.5)


def test_news_form_saves_focal(app, admin):
    """POST формы новости сохраняет focal_x/focal_y (задание №3)."""
    admin.post("/admin/news/new", data={"title": "Фокус-новость", "is_published": "1",
                                        "focal_x": "0.3", "focal_y": "0.7",
                                        "image": (png(), "n.png")},
               content_type="multipart/form-data", follow_redirects=True)
    with app.app_context():
        n = News.query.filter_by(title="Фокус-новость").first()
        assert n is not None
        assert n.focal_x == 0.3 and n.focal_y == 0.7


def test_event_form_saves_focus_pairs(app, admin):
    """POST формы события сохраняет poster_fx/fy и cover_fx/fy (задание №3)."""
    create_event(admin, poster=(png(), "p.png"), cover=(png(), "c.png"),
                 poster_fx="0.2", poster_fy="0.6", cover_fx="0.8", cover_fy="0.4")
    with app.app_context():
        ev = Event.query.filter_by(title="Тестовый концерт").first()
        assert (ev.poster_fx, ev.poster_fy) == (0.2, 0.6)
        assert (ev.cover_fx, ev.cover_fy) == (0.8, 0.4)


def test_collective_form_saves_focal(app, admin):
    """POST формы коллектива сохраняет focal_x/focal_y (задание №3)."""
    admin.post("/admin/collectives/new", data={"name": "Фокус-оркестр", "is_published": "1",
                                               "focal_x": "0.25", "focal_y": "0.75",
                                               "logo": (png(), "l.png")},
               content_type="multipart/form-data", follow_redirects=True)
    with app.app_context():
        c = Collective.query.filter_by(name="Фокус-оркестр").first()
        assert c is not None
        assert c.focal_x == 0.25 and c.focal_y == 0.75


def test_event_row_object_position_when_focus_moved(app, admin):
    """Сдвинутый фокус афиши → object-position в строке /afisha; при 0.5 — нет."""
    create_event(admin, poster=(png(), "p.png"))
    with app.app_context():
        ev = Event.query.first()
        ev.poster_fx, ev.poster_fy = 0.2, 0.6
        db.session.commit()
    html = text(admin.get("/afisha"))
    assert "object-position: 20% 60%" in html


def test_object_position_absent_at_center(app):
    """Фокус в центре (0.5) — object-position не выводится, картинка как раньше."""
    client = app.test_client()
    login(client)
    create_event(client, poster=(png(), "p.png"))  # фокус по умолчанию 0.5
    html = text(client.get("/afisha"))
    assert "object-position" not in html


def test_news_page_object_position(app):
    with app.app_context():
        from filarmonia import utils
        db.session.add(News(title="Н-фокус", slug="n-fokus", image="n.png", is_published=True,
                            published_at=utils.now_msk(), focal_x=0.4, focal_y=0.1))
        db.session.commit()
    html = text(app.test_client().get("/novosti/n-fokus"))
    assert "object-position: 40% 10%" in html


def test_collectives_list_object_position(app):
    with app.app_context():
        db.session.add(Collective(name="О-фокус", slug="o-fokus", logo="l.png",
                                  is_published=True, focal_x=0.9, focal_y=0.5))
        db.session.commit()
    html = text(app.test_client().get("/kollektivy"))
    assert "object-position: 90% 50%" in html


# ==================== 4. Подзаголовки разделов админки ====================

def test_admin_pages_show_subtitle(app, admin):
    """Без настроек шаблон отдаёт прежний текст через `or` — регрессии нет."""
    assert "Концерты, спектакли и программы" in text(admin.get("/admin/events"))
    assert "Оркестры, ансамбли, солисты" in text(admin.get("/admin/collectives"))
    assert "Доступ к управлению сайтом" in text(admin.get("/admin/users"))


def test_subtitle_follows_setting_after_post(app, admin):
    """POST /admin/settings меняет подзаголовок раздела на новый текст."""
    with app.app_context():
        Setting.set("subtitle_admin_events", "Старый подзаголовок")
        db.session.commit()
    admin.post("/admin/settings", data={"subtitle_admin_events": "Новый текст раздела"},
               follow_redirects=True)
    html = text(admin.get("/admin/events"))
    assert "Новый текст раздела" in html and "Концерты, спектакли и программы" not in html


def test_editor_cannot_change_subtitles(app, editor):
    """Настройки правит только администратор."""
    assert editor.get("/admin/settings").status_code == 403
    r = editor.post("/admin/settings", data={"subtitle_admin_events": "Через редактора"})
    assert r.status_code == 403


# ==================== 5. Льготы по умолчанию ====================

def test_event_form_benefits_checked_for_new(app, admin):
    """В форме нового концерта галочка «Льготы» отмечена по умолчанию."""
    html = text(admin.get("/admin/events/new"))
    seg = html[html.index('name="show_benefits"') - 80: html.index('name="show_benefits"') + 80]
    assert "checked" in seg


# ==================== 6. Исполнители в строке афиши ====================

def _add_collective(app, name, slug):
    with app.app_context():
        c = Collective(name=name, slug=slug, is_published=True)
        db.session.add(c)
        db.session.commit()
        return c.id


def test_event_row_shows_collective_when_performers_empty(app, admin):
    cid = _add_collective(app, "Симфонический оркестр", "simfonicheskiy-orkestr")
    create_event(admin, collectives=[str(cid)])  # поле «Исполнители» пустое
    html = text(admin.get("/afisha"))
    assert "eventrow__performers" in html
    assert "Исполнители:" in html and "Симфонический оркестр" in html


def test_event_row_both_sources_no_duplicate(app, admin):
    cid = _add_collective(app, "Народный хор", "narodnyy-hor-2")
    create_event(admin, title="Двойная строка", collectives=[str(cid)],
                 performers="<p>Народный хор; Пётр Сидоров</p>")
    html = text(admin.get("/afisha"))
    row = html[html.index("eventrow__performers"):]
    row = row[:row.index("</div>")]
    assert row.count("Народный хор") == 1, "коллектив показан дважды в строке афиши"
    assert "Пётр Сидоров" in row


def test_афиша_показывает_длинный_список_исполнителей_целиком(app, admin):
    """Последний исполнитель виден в афише, даже если список длиннее 220 символов."""
    names = "; ".join([
        "Смоленский русский народный оркестр имени В. П. Дубровского",
        "Государственный академический русский концертный оркестр имени В. В. Андреева",
        "Академический ансамбль песни и пляски имени А. В. Александрова",
        "Молодёжный симфонический оркестр",
        "Пётр Сидоров",
    ])
    assert len(names) > 220
    create_event(admin, performers=f"<p>{names}</p>")

    html = text(app.test_client().get("/afisha"))
    row = html.split('class="eventrow__performers">', 1)[1].split("</div>", 1)[0]
    assert names in row


def test_event_row_no_performers_no_line(app, admin):
    create_event(admin)  # ни коллективов, ни текста исполнителей
    html = text(admin.get("/afisha"))
    assert "eventrow__performers" not in html


# ==================== 7. Миграция 0022: значения = seed ====================

def test_migration_0022_values_match_seed(tmp_path):
    """Значения и заголовки в миграции 0022 совпадают с seed.SETTINGS — иначе на
    новой базе и после миграции будут разные тексты."""
    from filarmonia.seed import SETTINGS

    m22 = _load_migration("0022_admin_subtitles.py")
    by_key = {row[0]: row for row in SETTINGS}
    for key, value, title in m22.SUBTITLES:
        entry = by_key.get(key)
        assert entry is not None, f"Ключ {key} отсутствует в seed.SETTINGS"
        assert entry[1] == value, f"{key}: миграция={value!r}, seed={entry[1]!r}"
        assert entry[2] == title, f"{key}: title в миграции и seed не совпадают"


# ==================== 8. Баннеры: режим cover на главной ====================

def test_home_renders_banner_cover_mode(app, admin):
    """display_mode=cover → класс fit-contain отсутствует (CSS задаёт cover по умолчанию)."""
    _save_banner(admin, aspect_ratio="4:3", display_mode="cover")
    html = text(admin.get("/"))
    assert "fit-contain" not in html
    assert "partners__tile--ratio" in html
    assert "aspect-ratio: 4/3" in html


# ==================== 9. Focal на главной странице (event_card) ====================

def test_main_page_event_card_object_position(app, admin):
    """Сдвинутый фокус афиши в карточке на главной → object-position в HTML."""
    create_event(admin, poster=(png(), "p.png"), poster_fx="0.3", poster_fy="0.9")
    html = text(admin.get("/"))
    assert "object-position: 30% 90%" in html
