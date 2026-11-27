"""Общее для всех разделов панели: доступ, журнал, сохранение записей, файлы."""
import math
import os
import re
from functools import wraps
from urllib.parse import urlsplit

from flask import request, redirect, url_for, flash, g, abort, current_app

from ..models import (
    db, User, Event, EventBadge, MediaItem, Collective, News, Page, MenuItem, Document, Banner,
    Venue, Category, Festival, AfishaNotice, Appeal, Setting, ActionLog, Redirect, SurveyResponse, referenced_uploads,
)
from .. import reset_site_data, utils
from . import bp


PER_PAGE = 30

# Тип объекта для журнала: модель -> (ключ, подпись)
OBJECT_TYPES = {
    Event: ("event", "Событие"), News: ("news", "Новость"), Collective: ("collective", "Коллектив"),
    Page: ("page", "Страница"), MenuItem: ("menu", "Пункт меню"), Document: ("document", "Документ"),
    Banner: ("banner", "Баннер"), Venue: ("venue", "Площадка"), Category: ("category", "Жанр"),
    Festival: ("festival", "Фестиваль"), AfishaNotice: ("notice", "Изменение в афише"),
    User: ("user", "Сотрудник"), Appeal: ("appeal", "Обращение"), MediaItem: ("media", "Фото или видео"),
    EventBadge: ("badge", "Баннер на афише"), Setting: ("settings", "Настройки"),
    Redirect: ("redirect", "Перенаправление"), SurveyResponse: ("survey", "Ответ на анкету"),
}
OBJECT_LABELS = dict(OBJECT_TYPES.values())
ACTION_LABELS = {
    "create": "создал", "update": "изменил", "delete": "удалил", "copy": "скопировал",
    "move": "переставил", "purge": "удалил по сроку хранения",
}


# Доступ
def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not g.get("user"):
            return redirect(url_for("admin.login", next=request.path))
        return view(*args, **kwargs)

    return wrapper


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not g.get("user"):
            return redirect(url_for("admin.login", next=request.path))
        if not g.user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapper


# Управляющие символы: браузер выбрасывает табуляцию и переводы строк из адреса,
# поэтому «java<TAB>script:» и «/<TAB>/evil.ru» превращаются в опасные ссылки
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")

# Что можно поставить в поле «Ссылка»: страница сайта, внешний сайт, почта, телефон
# и якорь на той же странице. Остальное (javascript:, data:, vbscript: ...) отбрасывается.
URL_PREFIXES = ("https://", "http://", "mailto:", "tel:")
BAD_URL_TEXT = "Ссылка должна начинаться с «/», «https://», «http://», «mailto:» или «tel:»."


def safe_url(value) -> "str | None":
    """Проверяет ссылку из поля формы. Возвращает её очищенной либо None, если она недопустима.

    Пустая ссылка допустима (поля необязательные) и возвращается пустой строкой.
    Ссылки выводятся посетителям в href, поэтому «javascript:» от редактора
    выполнился бы в браузере администратора. Разрешены «/путь» (но не «//host»
    и не «/\\host» — это чужой сайт), «#якорь», https://, http://, mailto: и tel:.
    """
    value = value or ""
    if CONTROL_CHARS.search(value):
        return None
    value = value.strip()
    if not value:
        return ""
    if value.startswith("/"):
        return None if value.startswith(("//", "/\\")) else value
    if value.startswith("#"):
        return value
    return value if value.lower().startswith(URL_PREFIXES) else None


def safe_next(target: str) -> str:
    """Адрес возврата после входа — только внутри сайта.

    Без проверки ссылка `/admin/login?next=https://чужой-сайт` отправила бы
    сотрудника после ввода пароля на поддельную страницу. «//host» и «/\\host»
    браузер тоже понимает как чужой сайт, поэтому отсекаем и их. Табуляцию и
    переводы строк браузер из адреса выбрасывает («/<TAB>/evil.ru» -> «//evil.ru»),
    поэтому адрес с управляющими символами не принимается вовсе.
    """
    target = target or ""
    if (target.startswith("/") and not target.startswith(("//", "/\\"))
            and not CONTROL_CHARS.search(target)):
        parts = urlsplit(target)
        if not parts.scheme and not parts.netloc:
            return target
    return url_for("admin.dashboard")


@bp.context_processor
def inject_counters():
    """Число необработанных обращений — для красного кружка в левом меню."""
    if not g.get("user") or not g.user.is_admin:
        return {}
    return {"new_appeals": Appeal.query.filter_by(is_processed=False).count()}


# Общие помощники
def get_or_404(model, item_id):
    """Объект по идентификатору либо 404."""
    item = db.session.get(model, item_id)
    if item is None:
        abort(404)
    return item


def unique_slug(model, title: str, item, given: str = "") -> str:
    """Адрес страницы: введённый вручную либо построенный из заголовка.

    Через `slugify` проходят оба варианта: колонка `slug` объявлена уникальной,
    и занятый адрес, введённый руками, обрывал бы сохранение ошибкой базы.
    Занятый адрес получает числовой хвост: `kontsert`, `kontsert-2`.
    """
    def taken(candidate: str) -> bool:
        return model.query.filter(
            model.slug == candidate, model.id != item.id
        ).first() is not None

    return utils.slugify((given or "").strip() or title, taken)


SEO_TITLE_MAX = 200
SEO_DESCRIPTION_MAX = 300


def seo_text(value, limit: int) -> str:
    """Заголовок или описание для поисковиков: без управляющих символов и лишних пробелов, не длиннее limit."""
    value = CONTROL_CHARS.sub(" ", value or "")
    return " ".join(value.split())[:limit]


def set_seo(item, form) -> None:
    """Читает поля «Для поисковиков» (seo_title, seo_description) у события, коллектива или новости."""
    item.seo_title = seo_text(form.get("seo_title"), SEO_TITLE_MAX)
    item.seo_description = seo_text(form.get("seo_description"), SEO_DESCRIPTION_MAX)


def keep_old_address(item, old_url: str, was_published: bool) -> str:
    """Смена адреса опубликованной записи: старый адрес навсегда ведёт на новый.

    Вызывается после установки нового slug и до save(): перенаправление
    сохраняется тем же commit. Цепочек не создаём — правила, которые вели на
    старый адрес, переписываются сразу на новый; правило, стоящее на новом
    (живом) адресе, удаляется, иначе при возврате к прежнему адресу получилась бы петля.
    Правило для старого адреса, которое вело в другое место (адрес успел занять другой записью,
    а теперь освободился), переписывается на текущую запись: прежний адрес живёт именно на ней.
    Возвращает пояснение для сообщения «Сохранено» либо пустую строку.
    """
    new_url = item.url
    if not old_url or old_url == new_url:
        return ""
    Redirect.query.filter(Redirect.old_path == new_url).delete(synchronize_session=False)
    if not was_published:
        return ""
    Redirect.query.filter(Redirect.new_url == old_url).update({"new_url": new_url}, synchronize_session=False)
    existing = Redirect.query.filter(Redirect.old_path == old_url).first()
    if existing is None:
        db.session.add(Redirect(old_path=old_url, new_url=new_url, hits=0))
    elif existing.new_url != new_url:
        existing.new_url = new_url
    return f" Со старого адреса {old_url} настроено перенаправление на новый."


def publish_choice(item) -> bool:
    """Показывать ли запись на сайте после сохранения.

    Кнопки формы присылают publish=1 («Опубликовать») или publish=0
    («Снять с публикации»). Обычное «Сохранить» и «Предпросмотр» статус
    не меняют: новая запись остаётся черновиком, опубликованная — на сайте.
    Поле is_published — от прежней формы с флажком.
    """
    choice = request.form.get("publish")
    if choice in ("0", "1"):
        return choice == "1"
    if request.form.get("is_published"):
        return True
    return bool(item.id and item.is_published)


def uploaded_name(field: str, kinds=("image",)) -> str:
    """Сохраняет файл из поля формы. Пустая строка — файл не выбирали.

    При недопустимом расширении `utils.save_upload` бросает ValueError,
    который обработчик формы превращает в сообщение редактору.
    """
    uploaded = request.files.get(field)
    if uploaded and uploaded.filename:
        return utils.save_upload(uploaded, kinds)
    return ""


def rich(field: str) -> str:
    """Текст из визуального редактора — без скриптов и чужих атрибутов."""
    return utils.clean_html(request.form.get(field, ""))


def focal_pair(form, name_x: str = "focal_x", name_y: str = "focal_y") -> tuple:
    """Доли ширины и высоты точки фокуса картинки. Возвращает (x, y) ∈ [0; 1], по центру по умолчанию.
    При недопустимом значении (не число или вне диапазона) — центр (0.5, 0.5)."""
    def part(field_name: str):
        try:
            value = float(form.get(field_name, ""))
        except (TypeError, ValueError):
            return 0.5
        return min(1.0, max(0.0, value))
    return part(name_x), part(name_y)


# Пресеты рамки из пикера админки; на рендер не влияют, нужны только чтобы
# восстановить выбор редактора. Всё остальное (в том числе подставленное вместо
# пресета) сводится к пустой строке — кадр при этом сохраняется как есть.
CROP_RATIOS = ("16:9", "16:10", "4:3", "1:1", "3:4", "free", "full", "")
CROP_MIN = 0.05  # рамка меньше 5 % стороны — случайность или мусор, берём весь кадр


def crop_rect(form, prefix: str = "crop") -> tuple:
    """Прямоугольный кадр из формы: (x, y, w, h, ratio), доли ∈ [0; 1].

    Клиент рисует рамку поверх превью и шлёт доли `{prefix}_x/_y/_w/_h` и выбранный
    `{prefix}_ratio`. Любое значение вне [0; 1] или неразобранное — мусор из формы,
    берём полный кадр: запись обязана остаться в прежнем виде, а не превратиться в
    полоску или уехать за край. Рамка не выходит за правый/нижний край (x + w ≤ 1,
    y + h ≤ 1), а слишком узкая (w или h < CROP_MIN) — явная ошибка, тоже полный кадр.
    """
    def part(field_name: str, default: float):
        try:
            value = float(form.get(field_name, ""))
        except (TypeError, ValueError):
            return default
        if not math.isfinite(value):
            return None
        return None if value < 0.0 or value > 1.0 else value

    x = part(f"{prefix}_x", 0.0)
    y = part(f"{prefix}_y", 0.0)
    w = part(f"{prefix}_w", 1.0)
    h = part(f"{prefix}_h", 1.0)
    ratio = form.get(f"{prefix}_ratio", "")
    ratio = ratio if ratio in CROP_RATIOS else ""
    if None in (x, y, w, h) or w < CROP_MIN or h < CROP_MIN:
        return (0.0, 0.0, 1.0, 1.0, "")
    # round(…, 9) убирает шум вычитания: 1.0 - 0.8 = 0.19999999999999996,
    # из-за которого один и тот же кадр давал бы разные имена вариантов
    return (x, y, round(min(w, 1.0 - x), 9), round(min(h, 1.0 - y), 9), ratio)


def crop_changed(old_obj, new_values, field_prefix: str = "crop") -> bool:
    """Сдвинулся ли кадр по сравнению с записью: пересобирать копии или нет.

    Пресет (ratio) не учитывается — он только для пикера и на файлы не влияет.
    Новый объект (old_obj=None) всегда «изменён»: копии делаются при загрузке файла.
    """
    if old_obj is None:
        return True
    for index, part in enumerate(("x", "y", "w", "h")):
        old = getattr(old_obj, f"{field_prefix}_{part}", None)
        if old is None or abs(float(old) - float(new_values[index])) > 1e-6:
            return True
    return False


def apply_crop(item, form, prefix: str = "crop", reloaded: bool = False) -> tuple:
    """Ставит кадр из формы в поля `{prefix}_x/_y/_w/_h/_ratio` записи.

    Возвращает (rect, rebuild): rect — применённый кадр, rebuild — нужно ли
    после commit пересобрать копии (`rebuild_crop`).

    `reloaded` — обложку загрузили новым файлом. Прежние доли привязаны к прежним
    пикселям, поэтому кадр сбрасывается в полный (решение 5 плана), а пересборка
    не нужна: `save_upload` уже сделал свежие копии полного кадра.
    """
    if reloaded:
        rect = utils.FULL_CROP
        rebuild = False
    else:
        rect = crop_rect(form, prefix)
        rebuild = crop_changed(item, rect, prefix)
    for index, part in enumerate(("x", "y", "w", "h")):
        setattr(item, f"{prefix}_{part}", rect[index])
    setattr(item, f"{prefix}_ratio", rect[4])
    return rect, rebuild


def rebuild_crop(name: str, rect) -> None:
    """Пересобирает уменьшенные копии файла под кадр rect (доли оригинала).

    Вызывается после commit: сорвётся пересборка — сайт останется на прежних
    копиях, а не без картинок. Ошибки Pillow пишет в лог `make_variants`.
    """
    if not name:
        return
    size = utils.image_size(utils.UPLOADS_PREFIX + name)
    if not size:
        return
    box = utils.crop_box(rect, size[0], size[1])
    utils.rebuild_variants(
        os.path.join(current_app.config["UPLOAD_FOLDER"], name), box, utils.crop_tag(rect)
    )


def sorted_by(query, columns: dict, default: str, default_dir: str = "asc",
              joins: dict = None, tiebreak=None):
    """Сортирует список по столбцу из адреса: ?sort=<ключ>&dir=asc|desc.

    columns — {ключ: колонка}; чужой ключ из адреса игнорируется, и список
    идёт в порядке по умолчанию. joins — {ключ: модель} для столбцов из
    связанной таблицы (площадка события, раздел страницы): присоединяем её,
    только когда сортируют по этому столбцу. Пустые значения уходят в конец
    при любом направлении. Возвращает запрос и {"key", "dir"} для шаблона.
    """
    key = request.args.get("sort")
    if key in columns:
        direction = "desc" if request.args.get("dir") == "desc" else "asc"
    else:
        key, direction = default, default_dir
    if joins and key in joins:
        query = query.outerjoin(*joins[key]) if isinstance(joins[key], tuple) \
            else query.outerjoin(joins[key])
    column = columns[key]
    order = (column.desc() if direction == "desc" else column.asc()).nullslast()
    query = query.order_by(order, tiebreak) if tiebreak is not None else query.order_by(order)
    return query, {"key": key, "dir": direction}


def search_text() -> str:
    return (request.args.get("q") or "").strip()


def paginated(query, per_page: int = PER_PAGE):
    page = utils.parse_int(request.args.get("page"), 1)
    return query.paginate(page=page, per_page=per_page, error_out=False)


def edited(model):
    """Запись, открытая на правку из списка: ?edit=<id>. None — форма добавления."""
    item_id = utils.parse_int(request.args.get("edit"))
    return db.session.get(model, item_id) if item_id else None


def title_of(item) -> str:
    # Персональные данные гражданина в журнал не попадают: только номер обращения
    if isinstance(item, Appeal):
        return f"Обращение № {item.id}"
    for attr in ("title", "name", "login", "text"):
        value = getattr(item, attr, None)
        if value:
            return str(value)[:400]
    return ""


def log(action: str, item=None, details: str = "", object_type: str = "") -> None:
    """Запись в журнал действий. Сохраняется вместе с ближайшим commit.

    Любое изменение заодно сбрасывает настройки и меню, которые сайт держит
    в памяти: правка видна посетителям сразу, а не через полминуты.
    """
    reset_site_data()
    key = object_type or (OBJECT_TYPES.get(type(item), ("", ""))[0] if item is not None else "")
    user = g.get("user")
    db.session.add(ActionLog(
        user_id=user.id if user else None,
        user_name=(user.name or user.login) if user else "",
        action=action, object_type=key,
        object_id=getattr(item, "id", None) if item is not None else None,
        title=title_of(item) if item is not None else "", details=details[:400],
    ))


def touch(model, item_id) -> None:
    """Отмечает запись изменённой (updated_at): галерея, баннеры и связи лежат в других таблицах,
    и без этого отметка Last-Modified страницы не менялась бы. Сохраняется ближайшим commit."""
    if item_id:
        model.query.filter_by(id=item_id).update({"updated_at": utils.utcnow()}, synchronize_session=False)


def save(item, message: str):
    """Добавляет объект в сессию, если он новый, сохраняет и пишет в журнал."""
    created = item.id is None
    if created:
        db.session.add(item)
        db.session.flush()
    log("create" if created else "update", item)
    db.session.commit()
    flash(message, "ok")


def status_note(item, was_published: bool) -> str:
    """Пояснение к «Сохранено»: что теперь видно на сайте."""
    if item.is_published and not was_published:
        return " Запись опубликована и отображается на сайте."
    if not item.is_published and was_published:
        return " Запись снята с публикации и на сайте не отображается."
    if not item.is_published:
        return " Запись сохранена как черновик и доступна только сотрудникам."
    return ""


def after_save(item, edit_url: str):
    """Куда вести после сохранения: «Предпросмотр» открывает запись
    на сайте (черновик там видят только сотрудники), обычное — обратно в форму."""
    return redirect(item.url if request.form.get("then") == "view" else edit_url)


def files_of(item) -> list:
    """Файлы, которые принадлежат записи: афиша, обложка, фото галереи."""
    names = []
    for attr in ("poster", "cover", "image", "logo", "file", "preview"):
        value = getattr(item, attr, None)
        if isinstance(value, str) and value:
            names.append(value)
    for media in getattr(item, "media", None) or []:
        names += [media.file, media.preview]
    for doc in getattr(item, "documents", None) or []:
        names.append(doc.file)
    return [n for n in names if n]


def release_files(names) -> None:
    """Удаляет с диска файлы, на которые в базе больше никто не ссылается.

    Вызывается после commit: если сохранение сорвалось, файлы остаются на месте.
    """
    names = {n for n in names if n}
    if names:
        utils.delete_uploads(names - referenced_uploads())


def replace_file(item, attr: str, new_name: str) -> list:
    """Ставит новый файл вместо прежнего. Возвращает прежний — на удаление."""
    if not new_name:
        return []
    old = getattr(item, attr, "") or ""
    setattr(item, attr, new_name)
    return [old] if old and old != new_name else []


def delete_record(model, item_id: int, back: str, message: str = "", guard=None):
    """Удаляет запись вместе с её файлами и возвращает к списку раздела.

    guard(item) объясняет, почему удалять нельзя (пустая строка — можно):
    например, на страницу ещё ведут пункты меню.
    """
    item = get_or_404(model, item_id)
    reason = guard(item) if guard else ""
    if reason:
        flash(reason, "error")
        return redirect(url_for(back))
    names = files_of(item)
    log("delete", item)
    db.session.delete(item)
    db.session.commit()
    release_files(names)
    if message:
        flash(message, "ok")
    return redirect(url_for(back))
