"""Модели базы данных Смоленской областной филармонии."""

import re
import sqlite3

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event, inspect, text
from sqlalchemy.engine import Engine
from werkzeug.security import check_password_hash, generate_password_hash

from . import utils as _utils
from .utils import now_msk, utcnow

db = SQLAlchemy()

UPLOADS_URL = "/static/uploads/"


@event.listens_for(Engine, "connect")
def _sqlite_unicode_lower(dbapi_connection, _record):
    """Поиск без учёта регистра для русских букв на SQLite.

    `ilike` на SQLite превращается в `lower(колонка) LIKE lower(запрос)`, а
    встроенный lower в SQLite переводит в строчные только латиницу: «Концерт»
    не находился по запросу «концерт». Подменяем его питоновским str.lower.
    PostgreSQL на боевом сервере понимает регистр кириллицы сам, его не трогаем.
    """
    if isinstance(dbapi_connection, sqlite3.Connection):
        dbapi_connection.create_function(
            "lower", 1, lambda value: value.lower() if isinstance(value, str) else value,
            deterministic=True,
        )


class HasMedia:
    """Общее для событий, коллективов, новостей и альбомов: фото и видео.

    Списки берутся из уже загруженного `media`, без дополнительных запросов.
    """

    @property
    def photos(self) -> list:
        return [m for m in self.media if m.kind == "photo"]

    @property
    def videos(self) -> list:
        return [m for m in self.media if m.kind == "video"]


class HasFocal:
    """Точка фокуса главной картинки записи — доли ширины и высоты от 0 до 1.

    Плитки сайта обрезают картинку (`object-fit: cover`), и лицо музыканта
    могло оказаться отрезанным. Редактор отмечает, какую часть беречь, а шаблон
    превращает отметку в CSS `object-position`. 0.5 — центр, картинка стоит
    как раньше, поэтому старые записи и записи без отметки не меняются.
    """

    focal_x = db.Column(db.Float, default=0.5, nullable=False, server_default="0.5")
    focal_y = db.Column(db.Float, default=0.5, nullable=False, server_default="0.5")


class HasCrop:
    """Прямоугольный кадр главной картинки записи — доли ширины и высоты от 0 до 1.

    Плитки сайта обрезают картинку (`object-fit: cover`), и лицо музыканта
    могло оказаться отрезанным. Редактор выделяет прямоугольник, а шаблон
    превращает его в серверную копию, из которой сайт показывает именно
    выбранную область. (0, 0, 1, 1) — полный кадр, значение по умолчанию,
    поэтому старые записи и записи без рамки не меняются.
    """

    crop_x = db.Column(db.Float, default=0.0, nullable=False, server_default="0")
    crop_y = db.Column(db.Float, default=0.0, nullable=False, server_default="0")
    crop_w = db.Column(db.Float, default=1.0, nullable=False, server_default="1")
    crop_h = db.Column(db.Float, default=1.0, nullable=False, server_default="1")
    crop_ratio = db.Column(db.String(16), default="", nullable=False, server_default="")

    @property
    def has_crop(self) -> bool:
        """Задан ли кадр: доли (w, h) не покрывают весь файл."""
        return _utils.crop_is_set((self.crop_x, self.crop_y, self.crop_w, self.crop_h))

    @property
    def crop_tag(self) -> str:
        """6 hex-символов кадра — часть имени уменьшенных копий."""
        return _utils.crop_tag((self.crop_x, self.crop_y, self.crop_w, self.crop_h))

    def crop_box(self, width: int, height: int):
        """Пиксельные границы (l, t, r, b) кадра либо None при полном кадре."""
        return _utils.crop_box(
            (self.crop_x, self.crop_y, self.crop_w, self.crop_h), width, height
        )


# Пользователи
class User(db.Model):
    """Сотрудник, работающий с панелью администратора."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    login = db.Column(db.String(64), unique=True, nullable=False)
    name = db.Column(db.String(160), nullable=False, default="")
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(32), nullable=False, default="editor")  # admin | editor
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_login_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=utcnow)

    def set_password(self, raw: str) -> None:
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw: str) -> bool:
        return check_password_hash(self.password_hash, raw)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


# Настройки
class Setting(db.Model):
    """Пары ключ-значение: телефоны, адрес, видео на главной, тексты по умолчанию."""

    __tablename__ = "settings"

    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.Text, default="")
    title = db.Column(db.String(160), default="")
    group = db.Column(db.String(64), default="Общие")
    kind = db.Column(db.String(16), default="text")  # text | textarea | html | file | bool

    @staticmethod
    def get(key: str, default: str = "") -> str:
        row = db.session.get(Setting, key)
        return row.value if row and row.value else default

    @staticmethod
    def set(key: str, value: str) -> None:
        row = db.session.get(Setting, key)
        if row is None:
            row = Setting(key=key)
            db.session.add(row)
        row.value = value


# Меню/страницы
class Page(db.Model, HasMedia):
    """Статическая страница (Об учреждении, Услуги, Отчёты, НПА и т.д.).

    К странице можно прикрепить фото и видео: так на «Структуре и органах
    управления» размещают схему, а фото «Истории» идут в карусель на главной.
    """

    __tablename__ = "pages"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(160), unique=True, nullable=False)
    title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, default="")
    parent_id = db.Column(db.Integer, db.ForeignKey("pages.id"))
    sort = db.Column(db.Integer, default=100)
    is_published = db.Column(db.Boolean, default=True, nullable=False)
    show_in_menu = db.Column(db.Boolean, default=True, nullable=False)
    show_in_footer = db.Column(db.Boolean, default=False, nullable=False)
    # page | documents | documents_years | nok | contacts | pushkin | benefits
    template = db.Column(db.String(32), default="page")
    seo_description = db.Column(db.String(400), default="")
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    children = db.relationship(
        "Page",
        backref=db.backref("parent", remote_side=[id]),
        order_by="Page.sort",
        cascade="all",
    )
    media = db.relationship(
        "MediaItem", backref="page", order_by="MediaItem.sort",
        cascade="all, delete-orphan",
    )

    @property
    def url(self) -> str:
        return f"/info/{self.slug}"

    @property
    def has_documents(self) -> bool:
        return self.template in DOCUMENT_TEMPLATES


# Страницы, под текстом которых выводится список документов. Документ
# попадает на страницу, если его категория совпадает с заголовком страницы.
# nok — «Независимая оценка качества»: анкета с QR-кодом и документы по годам.
DOCUMENT_TEMPLATES = ("documents", "documents_years", "nok")


class MenuItem(db.Model):
    """Пункт главного меню. Может вести на страницу, раздел или внешний адрес."""

    __tablename__ = "menu_items"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    url = db.Column(db.String(400), default="")
    page_id = db.Column(db.Integer, db.ForeignKey("pages.id"))
    parent_id = db.Column(db.Integer, db.ForeignKey("menu_items.id"))
    sort = db.Column(db.Integer, default=100)
    is_published = db.Column(db.Boolean, default=True, nullable=False)

    page = db.relationship("Page")
    children = db.relationship(
        "MenuItem",
        backref=db.backref("parent", remote_side=[id]),
        order_by="MenuItem.sort",
        cascade="all",
    )

    @property
    def href(self) -> str:
        if self.page_id and self.page:
            return self.page.url
        return self.url or "#"


# Афиша
event_collectives = db.Table(
    "event_collectives",
    db.Column("event_id", db.Integer, db.ForeignKey("events.id"), primary_key=True),
    db.Column("collective_id", db.Integer, db.ForeignKey("collectives.id"), primary_key=True),
)

event_festivals = db.Table(
    "event_festivals",
    db.Column("event_id", db.Integer, db.ForeignKey("events.id"), primary_key=True),
    db.Column("festival_id", db.Integer, db.ForeignKey("festivals.id"), primary_key=True),
)


class Festival(db.Model):
    """Фестиваль: метка на карточке концерта ведёт на его страницу с описанием и концертами."""

    __tablename__ = "festivals"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False)
    sort = db.Column(db.Integer, default=100)
    description = db.Column(db.Text, default="")

    @property
    def url(self) -> str:
        return f"/festivali/{self.slug}"


# Виды изменений в афише: ключ хранится в базе, подпись видит посетитель
NOTICE_KINDS = [
    ("cancel", "Отмена"),
    ("move", "Перенос"),
    ("venue", "Смена площадки"),
    ("other", "Изменение"),
]


class AfishaNotice(db.Model):
    """Изменение в афише: отмена, перенос концерта, смена площадки.

    Пока есть хотя бы одно действующее изменение, на главной и в афише
    всплывает окно «Изменения в афише». После даты «показывать до»
    запись пропадает с сайта сама, редактору не нужно её снимать.

    Запись можно связать с концертом из афиши: тогда «Подробнее» ведёт
    на его страницу и не ломается, если у концерта сменится адрес.
    Удалили концерт — связь пропадает, остаётся ссылка, введённая вручную.
    """

    __tablename__ = "afisha_notices"

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(16), default="other", nullable=False)
    text = db.Column(db.String(500), nullable=False)
    url = db.Column(db.String(500), default="")
    event_id = db.Column(db.Integer, db.ForeignKey("events.id", ondelete="SET NULL"))
    show_until = db.Column(db.DateTime)
    sort = db.Column(db.Integer, default=100)
    is_published = db.Column(db.Boolean, default=True, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    event = db.relationship("Event", backref="notices")

    @property
    def link(self) -> str:
        """Куда ведёт «Подробнее»: страница связанного концерта, иначе ссылка вручную.
        Снятый с публикации концерт посетителю не открыть — на него не ведём."""
        if self.event and self.event.is_published:
            return self.event.url
        return self.url or ""

    @property
    def kind_label(self) -> str:
        return dict(NOTICE_KINDS).get(self.kind, "Изменение")

    @staticmethod
    def active():
        """Опубликованные изменения, срок показа которых не истёк."""
        now = now_msk()
        return (
            AfishaNotice.query.filter(
                AfishaNotice.is_published.is_(True),
                (AfishaNotice.show_until.is_(None)) | (AfishaNotice.show_until >= now),
            )
            .order_by(AfishaNotice.sort, AfishaNotice.id.desc())
            .all()
        )


class Venue(db.Model):
    """Концертная площадка."""

    __tablename__ = "venues"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False)
    address = db.Column(db.String(300), default="")
    description = db.Column(db.Text, default="")
    map_embed = db.Column(db.Text, default="")  # код интерактивной карты


# Метки жанров для «Музыкального маршрута»: по ним подбираются концерты
# под ответы посетителя. Ключ хранится в базе, подпись видит редактор.
ROUTE_TAGS = [
    ("calm", "Спокойное вдохновение"),
    ("romance", "Тёплая романтика"),
    ("energy", "Энергия и драйв"),
    ("discover", "Новые открытия"),
    ("family", "Для семьи с детьми"),
]


class Category(db.Model):
    """Жанр или категория события: классика, детям, джаз, органная музыка."""

    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    slug = db.Column(db.String(160), unique=True, nullable=False)
    sort = db.Column(db.Integer, default=100)
    route_tags = db.Column(db.String(200), default="")  # ключи ROUTE_TAGS через запятую

    @property
    def tags(self) -> set:
        return {t for t in (self.route_tags or "").split(",") if t}


class Event(db.Model, HasMedia):
    """Концерт или спектакль."""

    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    slug = db.Column(db.String(300), unique=True, nullable=False)
    poster = db.Column(db.String(300), default="")  # афиша (вертикальная)
    cover = db.Column(db.String(300), default="")   # горизонтальное фото для карточки
    # Точки фокуса (см. HasFocal). Пары две, а не одна: афиша вертикальная и фото
    # горизонтальное обрезаются по-разному, единая отметка не спасла бы ни одну.
    poster_fx = db.Column(db.Float, default=0.5, nullable=False, server_default="0.5")
    poster_fy = db.Column(db.Float, default=0.5, nullable=False, server_default="0.5")
    cover_fx = db.Column(db.Float, default=0.5, nullable=False, server_default="0.5")
    cover_fy = db.Column(db.Float, default=0.5, nullable=False, server_default="0.5")
    # Кадр горизонтального фото для карточки (см. HasCrop). У Event поля с префиксом
    # cover_, потому что афиша (poster) кадрированию не подлежит — она показывается
     # целиком (object-fit: contain), серверный кроп обрезал бы текст макета.
    cover_crop_x = db.Column(db.Float, default=0.0, nullable=False, server_default="0")
    cover_crop_y = db.Column(db.Float, default=0.0, nullable=False, server_default="0")
    cover_crop_w = db.Column(db.Float, default=1.0, nullable=False, server_default="1")
    cover_crop_h = db.Column(db.Float, default=1.0, nullable=False, server_default="1")
    cover_crop_ratio = db.Column(db.String(16), default="", nullable=False, server_default="")
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    duration_min = db.Column(db.Integer)
    age_limit = db.Column(db.String(8), default="6+")
    price_min = db.Column(db.Integer)
    price_max = db.Column(db.Integer)
    # Явный признак «бесплатно»: без него пустая цена означает «цена не указана»
    is_free = db.Column(db.Boolean, default=False, nullable=False, server_default=db.false())
    # scheduled | cancelled | rescheduled | postponed, см. EVENT_STATUSES
    status = db.Column(db.String(16), default="scheduled", nullable=False, server_default="scheduled")
    previous_starts_at = db.Column(db.DateTime)  # прежняя дата перенесённого концерта
    venue_id = db.Column(db.Integer, db.ForeignKey("venues.id"))
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"))
    annotation = db.Column(db.Text, default="")        # короткий анонс для карточки
    description = db.Column(db.Text, default="")       # основной текст
    performers = db.Column(db.Text, default="")        # «Исполнители»
    organizer = db.Column(db.String(300), default="")
    # Заголовок и описание для поисковиков; пусто — берутся из названия и анонса
    seo_title = db.Column(db.String(200), default="", server_default="")
    seo_description = db.Column(db.String(300), default="", server_default="")

    ticket_url = db.Column(db.String(500), default="")  # ссылка билетной системы
    # ID сеанса в Яндекс Афише, например ticketsteam-825@496249: по нему
    # кнопки «Купить билет» открывают окно покупки
    yandex_id = db.Column(db.String(120), default="")
    tickets_left = db.Column(db.String(80), default="")  # «осталось более 100 билетов»
    hall_widget = db.Column(db.Text, default="")  # код схемы зала (виджет Яндекс Афиши)

    # Блоки, которые редактор включает и выключает на своё усмотрение
    show_pushkin = db.Column(db.Boolean, default=False, nullable=False)
    pushkin_text = db.Column(db.Text, default="")
    show_benefits = db.Column(db.Boolean, default=True, nullable=False)
    benefits_text = db.Column(db.Text, default="")
    show_media = db.Column(db.Boolean, default=True, nullable=False)

    is_published = db.Column(db.Boolean, default=True, nullable=False)
    is_new = db.Column(db.Boolean, default=False, nullable=False)
    is_featured = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    # Дата изменения — для карты сайта: по ней поисковик решает, что переобойти
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    venue = db.relationship("Venue", backref="events")
    category = db.relationship("Category", backref="events")
    collectives = db.relationship(
        "Collective", secondary=event_collectives, backref="events"
    )
    festivals = db.relationship(
        "Festival", secondary=event_festivals, backref="events", order_by="Festival.sort"
    )
    media = db.relationship(
        "MediaItem",
        backref="event",
        order_by="MediaItem.sort",
        cascade="all, delete-orphan",
    )
    badges = db.relationship(
        "EventBadge",
        backref="event",
        order_by="EventBadge.sort",
        cascade="all, delete-orphan",
    )

    @property
    def url(self) -> str:
        return f"/afisha/{self.slug}"

    @property
    def is_past(self) -> bool:
        return self.starts_at < now_msk()

    @property
    def card_image(self) -> str:
        """Картинка для карточки: горизонтальное фото, иначе первое из галереи, иначе афиша."""
        if self.cover:
            return UPLOADS_URL + self.cover
        first = next(iter(self.photos), None)
        if first:
            return first.src
        return (UPLOADS_URL + self.poster) if self.poster else ""

    @property
    def card_focus(self):
        """Точка фокуса картинки, выбранной card_image: (fx, fy)."""
        if self.cover:
            return self.cover_fx, self.cover_fy
        first = next(iter(self.photos), None)
        if first:
            return first.focal_x, first.focal_y
        if self.poster:
            # Афишу в панели не кадрируют; остаётся прежняя точка фокуса из focal_picker.
            return self.poster_fx, self.poster_fy
        return None, None

    # Кадр обложки карточки (Event не наследует HasCrop: у афиши кадра нет).
    @property
    def cover_has_crop(self) -> bool:
        return _utils.crop_is_set(
            (self.cover_crop_x, self.cover_crop_y, self.cover_crop_w, self.cover_crop_h)
        )

    @property
    def cover_crop_tag(self) -> str:
        return _utils.crop_tag(
            (self.cover_crop_x, self.cover_crop_y, self.cover_crop_w, self.cover_crop_h)
        )

    def cover_crop_box(self, width: int, height: int):
        return _utils.crop_box(
            (self.cover_crop_x, self.cover_crop_y, self.cover_crop_w, self.cover_crop_h),
            width, height,
        )

    @property
    def card_crop(self):
        """Кадр картинки card_image: (x, y, w, h, ratio) либо None при полном кадре.

        Тот же порядок выбора картинки, что у card_image и card_focus: обложка,
        иначе первое фото галереи, иначе афиша (у афиши кадра нет — None).
        """
        if self.cover:
            rect = (self.cover_crop_x, self.cover_crop_y, self.cover_crop_w, self.cover_crop_h)
            return rect + (self.cover_crop_ratio,) if _utils.crop_is_set(rect) else None
        first = next(iter(self.photos), None)
        if first:
            rect = (first.crop_x, first.crop_y, first.crop_w, first.crop_h)
            return rect + (first.crop_ratio,) if _utils.crop_is_set(rect) else None
        return None

    @property
    def age_number(self):
        """Возрастное ограничение числом: «6+» -> 6. Без отметки — None."""
        digits = "".join(ch for ch in (self.age_limit or "") if ch.isdigit())
        return int(digits) if digits else None

    @property
    def price_label(self) -> str:
        if self.is_free:
            return FREE_LABEL
        if self.price_min and self.price_max and self.price_max != self.price_min:
            return f"{self.price_min}–{self.price_max} ₽"
        if self.price_min:
            return f"от {self.price_min} ₽"
        return PRICE_UNKNOWN_LABEL

    @property
    def status_label(self) -> str:
        """Пометка для карточек: «Отменён», «Перенесён», «Отложен»; у концерта по плану — пусто."""
        return "" if self.status in (None, "scheduled") else dict(EVENT_STATUSES).get(self.status, "")

    @property
    def is_cancelled(self) -> bool:
        return self.status == "cancelled"

    @property
    def sells_tickets(self) -> bool:
        """Продаются ли билеты по статусу: на отменённый и отложенный концерт — нет."""
        return self.status not in ("cancelled", "postponed")

    @property
    def can_buy(self) -> bool:
        """Показывать ли на странице события кнопку покупки и схему зала с покупкой."""
        return bool(self.sells_tickets and not self.is_past and (self.yandex_id or self.ticket_url))


# Статус концерта: ключ хранится в базе, подпись видит редактор (в форме события)
EVENT_STATUSES = [
    ("scheduled", "По плану"),
    ("cancelled", "Отменён"),
    ("rescheduled", "Перенесён"),
    ("postponed", "Отложен"),
]
FREE_LABEL = "Бесплатные пригласительные билеты в кассе филармонии"
PRICE_UNKNOWN_LABEL = "Цена уточняется"


class EventBadge(db.Model):
    """Всплывающий баннер поверх афиши события.

    Редактор задаёт текст, угол размещения и оформление; при наведении
    (или касании на телефоне) баннер раскрывается и показывает подсказку.
    """

    __tablename__ = "event_badges"

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    text = db.Column(db.String(120), nullable=False)      # короткая надпись
    hint = db.Column(db.String(400), default="")          # расшифровка
    url = db.Column(db.String(400), default="")           # необязательная ссылка
    position = db.Column(db.String(20), default="top-left")
    style = db.Column(db.String(20), default="brick")     # brick | gold | ink | light
    icon = db.Column(db.String(40), default="")
    sort = db.Column(db.Integer, default=100)


# Медиагалерея
class MediaItem(db.Model, HasFocal, HasCrop):
    """Фото или видео. Прикрепляется к событию, коллективу, новости или странице.

    Точка фокуса одна на запись: обложкой галереи работает `file`, а `preview`
    видео — картинка вторичная, её кадрируют по центру.

    Видео можно загрузить файлом либо вставить ссылкой на VK Видео, RuTube,
    Дзен, MAX — ссылка автоматически превращается в код проигрывателя.
    """

    __tablename__ = "media_items"

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(16), nullable=False, default="photo")  # photo | video
    file = db.Column(db.String(300), default="")      # загруженный файл
    url = db.Column(db.String(600), default="")       # ссылка на внешнее видео
    embed = db.Column(db.Text, default="")            # готовый код проигрывателя
    preview = db.Column(db.String(300), default="")   # обложка видео
    title = db.Column(db.String(300), default="")
    sort = db.Column(db.Integer, default=100)
    created_at = db.Column(db.DateTime, default=utcnow)

    event_id = db.Column(db.Integer, db.ForeignKey("events.id"))
    collective_id = db.Column(db.Integer, db.ForeignKey("collectives.id"))
    news_id = db.Column(db.Integer, db.ForeignKey("news.id"))
    page_id = db.Column(db.Integer, db.ForeignKey("pages.id"))

    @property
    def src(self) -> str:
        return (UPLOADS_URL + self.file) if self.file else self.url


# Коллективы
class Collective(db.Model, HasMedia, HasFocal, HasCrop):
    """Творческий коллектив филармонии."""

    __tablename__ = "collectives"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(300), nullable=False)
    slug = db.Column(db.String(300), unique=True, nullable=False)
    logo = db.Column(db.String(300), default="")
    lead = db.Column(db.String(300), default="")       # художественный руководитель
    annotation = db.Column(db.Text, default="")
    description = db.Column(db.Text, default="")
    contacts = db.Column(db.Text, default="")          # открывается в баннере
    seo_title = db.Column(db.String(200), default="", server_default="")
    seo_description = db.Column(db.String(300), default="", server_default="")
    sort = db.Column(db.Integer, default=100)
    is_published = db.Column(db.Boolean, default=True, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    media = db.relationship(
        "MediaItem", backref="collective", order_by="MediaItem.sort",
        cascade="all, delete-orphan",
    )

    @property
    def url(self) -> str:
        return f"/kollektivy/{self.slug}"


# Новости
class News(db.Model, HasMedia, HasFocal, HasCrop):
    """Новость: обложка (`image`) выводится на карточках и в шапке страницы."""
    __tablename__ = "news"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(400), nullable=False)
    slug = db.Column(db.String(400), unique=True, nullable=False)
    image = db.Column(db.String(300), default="")
    lead = db.Column(db.Text, default="")
    content = db.Column(db.Text, default="")
    published_at = db.Column(db.DateTime, default=utcnow, index=True)
    is_published = db.Column(db.Boolean, default=True, nullable=False)
    # Два вида новости: с фото и видео или только текст
    show_media = db.Column(db.Boolean, default=True, nullable=False)
    seo_title = db.Column(db.String(200), default="", server_default="")
    seo_description = db.Column(db.String(300), default="", server_default="")
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    media = db.relationship(
        "MediaItem", backref="news", order_by="MediaItem.sort",
        cascade="all, delete-orphan",
    )
    documents = db.relationship(
        "Document", backref="news", order_by="Document.sort, Document.id",
        cascade="all, delete-orphan",
    )

    @property
    def url(self) -> str:
        return f"/novosti/{self.slug}"


# Документы
class Document(db.Model):
    """Документ: устав, НПА, отчёт, план ФХД — или приложение к новости.

    Документ раздела находит свою страницу по категории (= заголовку страницы).
    У приложения к новости заполнен news_id, а категория пустая: в разделы
    «Документов» такой документ не попадает.
    """

    __tablename__ = "documents"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(400), nullable=False)
    file = db.Column(db.String(300), default="")
    url = db.Column(db.String(500), default="")
    category = db.Column(db.String(160), default="Учредительные документы")
    year = db.Column(db.Integer)
    doc_date = db.Column(db.Date)
    size_kb = db.Column(db.Integer)
    sort = db.Column(db.Integer, default=100)
    is_published = db.Column(db.Boolean, default=True, nullable=False)
    news_id = db.Column(db.Integer, db.ForeignKey("news.id"), index=True)

    @property
    def href(self) -> str:
        return (UPLOADS_URL + self.file) if self.file else self.url

    @property
    def ext(self) -> str:
        """Тип файла по расширению: «pdf», «docx». Пусто — расширения нет."""
        path = (self.file or self.url or "").split("?")[0].split("#")[0]
        name = path.rsplit("/", 1)[-1]
        return name.rsplit(".", 1)[-1].lower() if "." in name else ""

    @property
    def viewable(self) -> bool:
        """PDF браузер показывает сам — его можно открыть без скачивания."""
        return self.ext == "pdf"

    @property
    def is_image(self) -> bool:
        """Скан или фото документа: открывается в окне просмотра фотографий."""
        return self.ext in ("jpg", "jpeg", "png", "webp", "gif")


class Banner(db.Model):
    """Баннер-ссылка: Госуслуги, bus.gov.ru, партнёры, Пушкинская карта.

    Плитка ленты на главной имеет общую высоту; `aspect_ratio` («16:9», «1:1»)
    задаёт её ширину по пропорции картинки, иначе плитка остаётся прежней
    ширины. `display_mode` — как картинка стоит в плитке: `cover` заполняет её
    целиком (края обрезаются), `contain` вписывает картинку целиком с полями.
    """

    __tablename__ = "banners"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    image = db.Column(db.String(300), default="")
    url = db.Column(db.String(500), default="")
    place = db.Column(db.String(40), default="partners")  # partners | main | footer
    aspect_ratio = db.Column(db.String(20), default="", nullable=False, server_default="")
    display_mode = db.Column(db.String(20), default="cover", nullable=False, server_default="cover")
    sort = db.Column(db.Integer, default=100)
    is_published = db.Column(db.Boolean, default=True, nullable=False)


class Appeal(db.Model):
    """Обращение гражданина через интернет-приёмную."""

    __tablename__ = "appeals"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(300), nullable=False)
    email = db.Column(db.String(200), default="")
    phone = db.Column(db.String(80), default="")
    subject = db.Column(db.String(300), default="")
    message = db.Column(db.Text, nullable=False)
    consent = db.Column(db.Boolean, default=False, nullable=False)
    # Версия текста согласия (настройка consent_version) и время, когда его дали
    consent_version = db.Column(db.String(40), default="", server_default="")
    consent_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=utcnow)
    is_processed = db.Column(db.Boolean, default=False, nullable=False)
    note = db.Column(db.Text, default="")


class SurveyResponse(db.Model):
    """Заполненная анкета «Независимой оценки качества». Анонимна: ни имени, ни контактов."""

    __tablename__ = "survey_responses"

    id = db.Column(db.Integer, primary_key=True)
    survey = db.Column(db.String(40), nullable=False, index=True)   # ключ анкеты из surveys.py
    answers = db.Column(db.Text, nullable=False, default="{}")      # JSON, см. surveys.dumps
    created_at = db.Column(db.DateTime, default=utcnow, index=True)
    is_emailed = db.Column(db.Boolean, default=False, nullable=False)
    email_error = db.Column(db.String(400), default="")             # почему письмо не ушло


class ActionLog(db.Model):
    """Журнал действий в панели администратора: кто, когда и что изменил или удалил.

    Имя сотрудника и название объекта хранятся строкой: запись журнала должна
    пережить и удаление сотрудника, и удаление самого объекта.
    """

    __tablename__ = "action_log"

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)
    user_id = db.Column(db.Integer)
    user_name = db.Column(db.String(200), default="")
    action = db.Column(db.String(32), nullable=False)       # create | update | delete | ...
    object_type = db.Column(db.String(32), default="")      # event | news | page | ...
    object_id = db.Column(db.Integer)
    title = db.Column(db.String(400), default="")
    details = db.Column(db.String(400), default="")


class Throttle(db.Model):
    """Счётчик частых действий: неудачные входы, отправка обращений.

    Хранится в базе, а не в памяти процесса: у gunicorn несколько процессов,
    и счётчик в памяти каждого из них умножал бы лимит на их число, а
    перезапуск сайта обнулял бы блокировку.
    """

    __tablename__ = "throttles"

    key = db.Column(db.String(300), primary_key=True)   # «login:логин:адрес», «appeal:адрес»
    count = db.Column(db.Integer, default=0, nullable=False)
    last_at = db.Column(db.Float, default=0.0, nullable=False, index=True)  # время Unix


class Redirect(db.Model):
    """Постоянное перенаправление со старого адреса (например, прежнего сайта)."""

    __tablename__ = "redirects"

    id = db.Column(db.Integer, primary_key=True)
    old_path = db.Column(db.String(500), unique=True, nullable=False)   # «/afisha/old-page.html»
    new_url = db.Column(db.String(500), nullable=False)                 # «/afisha» или полный адрес
    hits = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)


def referenced_uploads() -> set:
    """Имена всех файлов из каталога загрузок, на которые ещё ссылается база.

    Файл удаляют с диска, только если его нет в этом наборе: одно и то же фото
    может стоять у нескольких записей (копия события делит фото с оригиналом).
    """
    columns = (
        Event.poster, Event.cover, MediaItem.file, MediaItem.preview, News.image,
        Collective.logo, Document.file, Banner.image,
    )
    names = set()
    for column in columns:
        names.update(v for (v,) in db.session.query(column).filter(column.isnot(None)) if v)
    names.update(v for (v,) in db.session.query(Setting.value).filter(Setting.kind == "file") if v)
    # Фото, вставленные прямо в текст описаний, страниц и новостей
    texts = (
        Event.description, Event.performers, Event.benefits_text, Event.pushkin_text,
        News.content, Page.content, Collective.description, Collective.contacts, Setting.value,
        Festival.description,
    )
    pattern = re.compile(re.escape(UPLOADS_URL) + r"([\w.\-]+)")
    for column in texts:
        for (value,) in db.session.query(column).filter(column.like(f"%{UPLOADS_URL}%")):
            names.update(pattern.findall(value or ""))
    return names


def upgrade_schema() -> list:
    """Дописывает в существующие таблицы колонки, появившиеся в моделях.

    `create_all` создаёт только недостающие таблицы, а в уже созданные новых
    колонок не добавляет — без этого обновлённый сайт падал бы на старой базе.
    Удалённые из моделей колонки остаются в базе нетронутыми: данные не теряются.
    Возвращает список добавленных колонок вида «таблица.колонка».
    """
    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())
    added = []
    for table in db.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        present = {c["name"] for c in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in present:
                continue
            ddl = f"ALTER TABLE {table.name} ADD COLUMN {column.name} " \
                  f"{column.type.compile(dialect=db.engine.dialect)}"
            default = column.default.arg if column.default is not None else None
            if isinstance(default, bool):
                ddl += f" DEFAULT {'TRUE' if default else 'FALSE'} NOT NULL"
            elif isinstance(default, (int, str)):
                ddl += " DEFAULT " + (str(default) if isinstance(default, int)
                                      else "'" + default.replace("'", "''") + "'")
            db.session.execute(text(ddl))
            added.append(f"{table.name}.{column.name}")
    db.session.commit()
    return added
