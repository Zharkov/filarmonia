"""Публичная часть сайта."""
import math
from datetime import datetime, timedelta, date

from flask import (
    Blueprint, render_template, request, abort, redirect, url_for,
    flash, make_response, current_app, g, send_from_directory,
)
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

from .models import (
    db, Event, Venue, Category, Collective, News, Page, Document, MenuItem,
    Banner, Appeal, Setting, Festival, AfishaNotice, SurveyResponse, DOCUMENT_TEMPLATES,
)
from . import mailer, surveys, throttle, utils
from .web import LOG_UNSAFE as CONTROL_CHARS, MOVED_PAGES, site_url, stand_closed

bp = Blueprint("public", __name__)

PER_PAGE_AFISHA = 15
PER_PAGE_NEWS = 12
SEARCH_LIMIT = 20
# Сколько карточек в карусели сразу и сколько подгружается при прокрутке
CAROUSEL_BATCH = 6
SIMILAR_EVENTS = 8
# Концерты старше этого срока не попадают в карту сайта
SITEMAP_ARCHIVE_DAYS = 365
CALENDAR_DAYS = 60
ROUTE_RESULTS = 6
# Длина текста обращения, знаков; остальные поля обрезаются по размеру колонок
APPEAL_MESSAGE_MAX = 10000
# Адреса, закрытые для приёма на тестовом стенде без пароля (см. web.stand_closed)
STAND_CLOSED_TEXT = ("Приём обращений и анкет на тестовой копии сайта отключён. "
                     "Отправка работает на боевом сайте.")

# «Музыкальный маршрут»: три вопроса и варианты ответа (ключ, подпись)
ROUTE_QUESTIONS = [
    ("who", "С кем вы идёте?", [
        ("solo", "Один"), ("couple", "Вдвоём"),
        ("family", "Семьёй с детьми"), ("friends", "С друзьями"),
    ]),
    ("mood", "Какую атмосферу ищете?", [
        ("calm", "Спокойное вдохновение"), ("romance", "Тёплая романтика"),
        ("energy", "Энергия и драйв"), ("discover", "Новые открытия"),
    ]),
    ("when", "Когда вам удобно?", [
        ("today", "Сегодня"), ("week", "На этой неделе"), ("month", "В этом месяце"),
    ]),
]
# Какая атмосфера обычно подходит компании — добавляет концерту очков в подборке
WHO_MOODS = {"solo": {"calm", "discover"}, "couple": {"romance"}, "friends": {"energy"}}
# Детям на концерт до этого возраста включительно
FAMILY_MAX_AGE = 6


def cards():
    """События для карточек: площадка, жанр и фото приезжают сразу.

    Без этого каждая карточка отдельно ходила бы в базу за площадкой
    и за фото — по два запроса на концерт.
    """
    return Event.query.options(
        joinedload(Event.venue), joinedload(Event.category), selectinload(Event.media),
        selectinload(Event.festivals),
    )


def upcoming_cards(flag: str = ""):
    """Предстоящие опубликованные концерты для каруселей, по порядку дат.

    flag — «pushkin» или «benefits»: только концерты с этой отметкой.
    Порядок с id в конце нужен, чтобы подгрузка по смещению не теряла
    и не повторяла концерты, идущие в одно время.
    """
    q = cards().filter(Event.is_published.is_(True), Event.starts_at >= utils.now_msk())
    if flag in FLAGGED_PAGES:
        q = q.filter(FLAGGED_PAGES[flag][0].is_(True))
    return q.order_by(Event.starts_at, Event.id)


def check_published(item, edit_url: str = "") -> None:
    """Скрытую запись видят только сотрудники, вошедшие в панель администратора; остальным — 404.

    Шаблон получает пометку и показывает плашку «Скрыто с сайта», чтобы редактор
    не принял предпросмотр за опубликованную страницу. Сотруднику там же
    ссылка обратно в форму редактирования.
    """
    if not item.is_published:
        if not g.get("user"):
            abort(404)
        g.draft = True
    if g.get("user"):
        g.edit_url = edit_url


# Главная
@bp.route("/")
def index():
    upcoming = upcoming_cards().limit(CAROUSEL_BATCH).all()
    news = (
        News.query.filter_by(is_published=True)
        .order_by(News.published_at.desc())
        .limit(3)
        .all()
    )
    banners = Banner.query.filter_by(is_published=True).order_by(Banner.sort).all()
    history = Page.query.filter_by(
        slug=Setting.get("history_page", "istoriya"), is_published=True
    ).first()

    answers = _route_answers()
    route = _route_pick(**answers) if all(answers.values()) else None
    return render_template(
        "public/index.html",
        upcoming=upcoming,
        news=news,
        banners=[b for b in banners if b.place == "partners"],
        history=history,
        day_strip=_day_strip(CALENDAR_DAYS),
        route_questions=ROUTE_QUESTIONS,
        answers=answers,
        route=route,
        notices=AfishaNotice.active(),
    )


# Музыкальный маршрут
@bp.route("/marshrut")
def route():
    """Подборка концертов по трём ответам.

    Скрипт главной запрашивает отсюда только кусок разметки с результатом.
    Без скрипта форма отправляется на главную и подборка приходит там же.
    """
    answers = _route_answers()
    if not all(answers.values()):
        return redirect(url_for("public.index", _anchor="marshrut"))
    return render_template("public/_route_result.html", route=_route_pick(**answers))


def _route_answers() -> dict:
    """Ответы из адреса; чужие значения отбрасываются."""
    return {
        key: request.args.get(key) if request.args.get(key) in {v for v, _ in options} else ""
        for key, _, options in ROUTE_QUESTIONS
    }


def _route_pick(who: str, mood: str, when: str) -> dict:
    """Подбирает концерты по ответам посетителя.

    Срок — жёсткий фильтр. Остальное начисляет очки: совпала атмосфера жанра —
    два, подходит компании — одно. Семье с детьми концерты старше 6+ не
    предлагаются вовсе. Если совпадений нет, показываем ближайшее в этот срок,
    чтобы посетитель не упирался в пустой экран.
    """
    now = utils.now_msk()
    # «Неделя» и «месяц» отсчитываются от сегодняшнего дня, а не по календарю:
    # иначе в воскресенье «на этой неделе» сводилось бы к одному вечеру
    ends = _day_end(now.date() + timedelta(days={"today": 0, "week": 6, "month": 30}[when]))
    candidates = (
        cards().filter(Event.is_published.is_(True),
                           Event.starts_at >= now, Event.starts_at <= ends)
        .order_by(Event.starts_at)
        .all()
    )
    if who == "family":
        candidates = [
            ev for ev in candidates
            if (ev.age_number is not None and ev.age_number <= FAMILY_MAX_AGE)
            or (ev.category and "family" in ev.category.tags)
        ]

    def score(ev) -> int:
        tags = set(ev.category.tags) if ev.category else set()
        if ev.is_new:
            tags.add("discover")
        points = 2 if mood in tags else 0
        if who == "family" and "family" in tags:
            points += 1
        elif tags & WHO_MOODS.get(who, set()):
            points += 1
        return points

    scored = [(score(ev), ev) for ev in candidates]
    matched = [ev for points, ev in sorted(scored, key=lambda p: (-p[0], p[1].starts_at)) if points]
    chosen = {"who": who, "mood": mood, "when": when}
    return {
        "events": (matched or candidates)[:ROUTE_RESULTS],
        "exact": bool(matched),
        # Подписи выбранных ответов — для строки «Вы выбрали: …»
        "labels": [dict(options)[chosen[key]] for key, _, options in ROUTE_QUESTIONS],
    }


def _day_strip(days: int = 21):
    """Лента ближайших дней с отметкой, есть ли в этот день концерты."""
    start = utils.now_msk().date()
    busy = {
        starts_at.date()
        for (starts_at,) in db.session.query(Event.starts_at).filter(
            Event.is_published.is_(True),
            Event.starts_at >= _day_start(start),
            Event.starts_at <= _day_end(start + timedelta(days=days - 1)),
        )
    }
    return [
        {"date": day, "has_events": day in busy}
        for day in (start + timedelta(days=i) for i in range(days))
    ]


def _periods(today: date) -> list:
    """Быстрые периоды афиши: (название, с, по). Заменяют ручной ввод двух дат."""
    sunday = today + timedelta(days=6 - today.weekday())
    saturday = max(today, sunday - timedelta(days=1))
    next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
    return [
        ("Сегодня", today, today),
        ("Выходные", saturday, sunday),
        ("Эта неделя", today, sunday),
        ("Этот месяц", today, next_month - timedelta(days=1)),
    ]


# Поля фильтра, которые на телефоне свёрнуты в панель «Фильтры»: их число
# показывается на кнопке, чтобы было видно, что фильтр включён.
# Пара дат «с» и «по» считается одним фильтром
PANEL_FILTERS = ("venue", "category", "price", "q")


def _day_start(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time())


def _day_end(day: date) -> datetime:
    return datetime.combine(day, datetime.max.time())


# Афиша
@bp.route("/afisha")
def afisha():
    q = cards().filter(Event.is_published.is_(True))

    day = utils.parse_date(request.args.get("day", ""))
    date_from = utils.parse_date(request.args.get("from", ""))
    date_to = utils.parse_date(request.args.get("to", ""))
    venue_slug = request.args.get("venue", "")
    category_slug = request.args.get("category", "")
    price_max = utils.parse_int(request.args.get("price"))
    pushkin = request.args.get("pushkin") == "1"
    benefits = request.args.get("benefits") == "1"
    only_new = request.args.get("new") == "1"
    show_past = request.args.get("archive") == "1"
    search = (request.args.get("q") or "").strip()
    sort = request.args.get("sort", "date")

    if day:
        q = q.filter(Event.starts_at >= _day_start(day), Event.starts_at <= _day_end(day))
    else:
        if date_from:
            q = q.filter(Event.starts_at >= _day_start(date_from))
        if date_to:
            q = q.filter(Event.starts_at <= _day_end(date_to))
        if not show_past and not date_from:
            q = q.filter(Event.starts_at >= utils.now_msk())

    if venue_slug:
        q = q.join(Venue).filter(Venue.slug == venue_slug)
    if category_slug:
        q = q.join(Category).filter(Category.slug == category_slug)
    if price_max:
        q = q.filter(or_(Event.price_min.is_(None), Event.price_min <= price_max))
    if pushkin:
        q = q.filter(Event.show_pushkin.is_(True))
    if benefits:
        q = q.filter(Event.show_benefits.is_(True))
    if only_new:
        q = q.filter(Event.is_new.is_(True))
    if search:
        like = search
        q = q.filter(
            or_(utils.like_ci(Event.title, like), utils.like_ci(Event.annotation, like),
                utils.like_ci(Event.description, like), utils.like_ci(Event.performers, like))
        )

    orders = {
        "price": (Event.price_min.asc().nullslast(), Event.starts_at),
        "title": (Event.title,),
        "date_desc": (Event.starts_at.desc(),),
    }
    q = q.order_by(*orders.get(sort, (Event.starts_at,)))

    page = utils.parse_int(request.args.get("page"), 1)
    events = q.paginate(page=page, per_page=PER_PAGE_AFISHA, error_out=False)
    if page > max(events.pages, 1):
        # Пустая страница с кодом 200 для поисковика — «мягкая» 404
        abort(404)

    return render_template(
        "public/afisha.html",
        events=events,
        venues=Venue.query.order_by(Venue.name).all(),
        categories=Category.query.order_by(Category.sort).all(),
        day_strip=_day_strip(CALENDAR_DAYS),
        selected_day=day,
        periods=_periods(utils.now_msk().date()),
        panel_count=sum(1 for key in PANEL_FILTERS if request.args.get(key))
                    + (1 if date_from or date_to else 0) + (1 if sort not in ("", "date") else 0),
        args=request.args,
        notices=AfishaNotice.active(),
    )


@bp.route("/afisha/<slug>")
def event(slug):
    ev = Event.query.filter_by(slug=slug).first_or_404()
    check_published(ev, url_for("admin.event_form", event_id=ev.id))
    # Когда концерт начался, страница меняется (исчезает продажа): отметка не раньше начала
    # (updated_at — UTC, starts_at — московское время). До начала будущую дату не берём.
    changed = ev.updated_at or ev.created_at
    if ev.is_past and ev.starts_at:
        changed = max(filter(None, (changed, utils.to_utc(ev.starts_at))))
    g.last_modified = changed
    similar = upcoming_cards().filter(Event.id != ev.id).limit(SIMILAR_EVENTS).all()
    return render_template("public/event.html", ev=ev, similar=similar)


@bp.route("/festivali/<slug>")
def festival(slug):
    """Страница фестиваля: описание и его концерты — сначала предстоящие, ниже прошедшие."""
    fest = Festival.query.filter_by(slug=slug).first_or_404()
    concerts = cards().filter(Event.is_published.is_(True), Event.festivals.any(id=fest.id))
    now = utils.now_msk()
    upcoming = concerts.filter(Event.starts_at >= now).order_by(Event.starts_at).all()
    past = concerts.filter(Event.starts_at < now).order_by(Event.starts_at.desc()).limit(SIMILAR_EVENTS).all()
    if g.get("user"):
        g.edit_url = url_for("admin.refs", festival=fest.id, _anchor="festival-form")
    return render_template("public/festival.html", fest=fest, upcoming=upcoming, past=past)


@bp.route("/kartochki-afishi")
def more_cards():
    """Следующая порция карточек для карусели: скрипт дописывает их в конец ленты."""
    offset = max(utils.parse_int(request.args.get("offset"), 0), 0)
    events = upcoming_cards(request.args.get("flag", "")).offset(offset).limit(CAROUSEL_BATCH).all()
    return render_template("public/_cards.html", events=events)


# Коллективы
@bp.route("/kollektivy")
def collectives():
    items = Collective.query.filter_by(is_published=True).order_by(Collective.sort).all()
    return render_template("public/collectives.html", items=items)


@bp.route("/kollektivy/<slug>")
def collective(slug):
    item = Collective.query.filter_by(slug=slug).first_or_404()
    check_published(item, url_for("admin.collective_form", item_id=item.id))
    events = (
        cards().filter(
            Event.is_published.is_(True),
            Event.starts_at >= utils.now_msk(),
            Event.collectives.any(id=item.id),
        )
        .order_by(Event.starts_at)
        .limit(SIMILAR_EVENTS)
        .all()
    )
    return render_template("public/collective.html", item=item, events=events)


# Новости
@bp.route("/novosti")
def news_list():
    page = utils.parse_int(request.args.get("page"), 1)
    items = (
        News.query.filter_by(is_published=True)
        .order_by(News.published_at.desc())
        .paginate(page=page, per_page=PER_PAGE_NEWS, error_out=False)
    )
    if page > max(items.pages, 1):
        abort(404)
    return render_template("public/news_list.html", items=items)


@bp.route("/novosti/<slug>")
def news_item(slug):
    item = News.query.filter_by(slug=slug).first_or_404()
    check_published(item, url_for("admin.news_form", item_id=item.id))
    # published_at — московское время, Last-Modified — UTC
    g.last_modified = item.updated_at or utils.to_utc(item.published_at)
    other = (
        News.query.filter(News.is_published.is_(True), News.id != item.id)
        .order_by(News.published_at.desc())
        .limit(3)
        .all()
    )
    documents = [d for d in item.documents if d.is_published]
    return render_template("public/news_item.html", item=item, other=other, documents=documents)


# Страницы и документы
# Страницы, под текстом которых выводятся концерты с отметкой:
# тип страницы -> (колонка-признак, параметр фильтра афиши)
FLAGGED_PAGES = {
    "pushkin": (Event.show_pushkin, "pushkin"),
    "benefits": (Event.show_benefits, "benefits"),
}


@bp.route("/info/<slug>")
def page(slug):
    if f"/info/{slug}" in MOVED_PAGES:
        # Страница с обращениями живёт на своём адресе, дубль поисковику не нужен
        return redirect(MOVED_PAGES[f"/info/{slug}"], 301)
    return _render_page(slug)


def _render_page(slug, survey_state=None):
    """Страница раздела. survey_state — результат неудачной отправки анкеты на странице НОК:
    {"key", "errors", "values"}; форма показывается заново с введёнными ответами."""
    pg = Page.query.filter_by(slug=slug).first_or_404()
    check_published(pg, url_for("admin.page_form", item_id=pg.id))
    documents, events, afisha_filter = [], [], None
    if pg.has_documents:
        documents = (
            Document.query.filter_by(is_published=True, category=pg.title, news_id=None)
            .order_by(Document.sort, Document.year.desc(), Document.id)
            .all()
        )
    elif pg.template in FLAGGED_PAGES:
        afisha_filter = FLAGGED_PAGES[pg.template][1]
        events = upcoming_cards(pg.template).limit(CAROUSEL_BATCH).all()
    return render_template("public/page.html", pg=pg, documents=documents,
                           events=events, afisha_filter=afisha_filter,
                           in_documents=_in_documents(pg),
                           surveys=surveys.SURVEYS.values(), survey_state=survey_state)


def _documents_menu():
    """Пункт «Документы» главного меню: его подпункты — подразделы документов."""
    return MenuItem.query.filter_by(url="/dokumenty", parent_id=None).first()


def _in_documents(pg) -> bool:
    """Стоит ли страница в разделе «Документы» — для хлебных крошек.

    Решает подменю «Документы»: «Независимая оценка качества» тоже страница
    со списком документов, но по требованию заказчика вынесена из раздела
    в меню отдельной ссылкой. Без такого пункта меню — любая страница документов.
    """
    if pg.parent or not pg.has_documents:
        return False
    parent = _documents_menu()
    if parent is None:
        return True
    return any(c.page_id == pg.id for c in parent.children)


@bp.route("/dokumenty")
def documents():
    """Оглавление документов: только названия подразделов, сами списки — внутри.

    Состав и порядок берутся из подпунктов «Документы» главного меню: редактор
    правит их в разделе «Меню», и плитки здесь совпадают с выпадающим списком.
    Если такого пункта меню нет — все опубликованные страницы со списком документов.
    """
    parent = _documents_menu()
    sections = []
    if parent is not None:
        sections = [
            {"title": c.title, "href": c.href, "slug": c.page.slug if c.page else ""}
            for c in sorted(parent.children, key=lambda c: (c.sort or 0, c.id))
            if c.is_published and (c.page is None or c.page.is_published)
        ]
    if not sections:
        sections = [
            {"title": p.title, "href": p.url, "slug": p.slug}
            for p in Page.query.filter(Page.template.in_(DOCUMENT_TEMPLATES), Page.is_published.is_(True))
            .order_by(Page.sort, Page.title)
        ]
    return render_template("public/documents.html", sections=sections)


# Карта сайта для посетителей
@bp.route("/karta-sajta")
def site_map():
    """Все разделы сайта списком: главное меню, затем страницы, которых в меню нет."""
    linked = {
        page_id for (page_id,) in db.session.query(MenuItem.page_id).filter(MenuItem.page_id.isnot(None))
    }
    q = Page.query.filter(Page.is_published.is_(True))
    if linked:
        q = q.filter(Page.id.notin_(linked))
    other = [p for p in q.order_by(Page.title).all() if p.url not in MOVED_PAGES]
    festivals = Festival.query.order_by(Festival.sort, Festival.name).all()
    return render_template("public/site_map.html", other=other, festivals=festivals)


# Интернет-приёмная
# Время последней отправки с адреса хранится в таблице throttles — чтобы форму
# не забивали роботы. Счётчик общий для всех процессов сайта.
def _appeal_key() -> str:
    return f"appeal:{request.remote_addr or ''}"


def _appeal_back() -> str:
    """Куда вернуть после отправки: форма стоит и на странице «Контакты».

    Принимается только адрес страницы сайта вида /info/…, иначе поле
    превратилось бы в перенаправление на чужой сайт.
    """
    back = request.form.get("back", "")
    if (back.startswith("/info/") and "//" not in back and "\\" not in back
            and not CONTROL_CHARS.search(back)):
        return back + "#feedback"
    return url_for("public.appeals")


def _field(name: str, limit: int) -> str:
    """Поле формы обращения по длине колонки. Нулевой символ PostgreSQL в тексте не принимает."""
    return request.form.get(name, "").replace("\x00", "").strip()[:limit]


def appeal_too_soon() -> bool:
    """Правда, если с этого адреса только что уже отправляли обращение."""
    return throttle.seconds_since(_appeal_key()) < current_app.config["APPEAL_INTERVAL_SECONDS"]


@bp.route("/obrashcheniya", methods=["GET", "POST"])
def appeals():
    if request.method == "POST":
        if request.form.get("website"):
            # Поле-приманка скрыто стилями: его заполняют только роботы.
            # Отвечаем как при успехе, чтобы не подсказывать, что письмо не ушло.
            flash("Обращение принято. Ответ придёт в течение 30 дней.", "ok")
            return redirect(_appeal_back())
        if stand_closed():
            flash(STAND_CLOSED_TEXT, "error")
        elif appeal_too_soon():
            flash("Обращение уже отправлено. Следующее можно отправить через минуту.", "error")
        elif not request.form.get("consent"):
            flash("Без согласия на обработку персональных данных обращение отправить нельзя.", "error")
        elif not request.form.get("name") or not request.form.get("message"):
            flash("Заполните имя и текст обращения.", "error")
        elif "@" not in request.form.get("email", "").strip()[1:-1]:
            # Ответ на обращение уходит на почту — без адреса ответить некуда
            flash("Укажите адрес электронной почты: на него будет направлен ответ.", "error")
        else:
            db.session.add(
                Appeal(
                    name=_field("name", 300),
                    email=_field("email", 200),
                    phone=_field("phone", 80),
                    subject=_field("subject", 300),
                    message=_field("message", APPEAL_MESSAGE_MAX),
                    consent=True,
                    # Какую редакцию текста согласия увидел гражданин и когда его дал
                    consent_version=Setting.get("consent_version", "")[:40],
                    consent_at=utils.utcnow(),
                )
            )
            db.session.commit()
            throttle.hit(_appeal_key(), current_app.config["APPEAL_INTERVAL_SECONDS"])
            flash("Обращение принято. Ответ придёт в течение 30 дней.", "ok")
            return redirect(_appeal_back())
        if request.form.get("back"):
            # Ошибка в форме на «Контактах»: сообщение показываем там же
            return redirect(_appeal_back())
    pg = Page.query.filter_by(slug="internet-priemnaya", is_published=True).first()
    return render_template("public/appeals.html", pg=pg)


# Анкеты «Независимой оценки качества»
# Ответы анонимны. Пауза между отправками хранится в той же таблице throttles,
# что и у обращений; поле-приманка «website» — тоже.
def _survey_key(survey) -> str:
    return f"survey:{survey.key}:{request.remote_addr or ''}"


@bp.route("/info/<slug>/anketa/<key>", methods=["POST"])
def survey_submit(slug, key):
    pg = Page.query.filter_by(slug=slug, template="nok").first_or_404()
    check_published(pg, url_for("admin.page_form", item_id=pg.id))
    survey = surveys.get(key)
    if survey is None:
        abort(404)
    back = f"{pg.url}#anketa-{survey.key}"
    thanks = "Спасибо, ваши ответы отправлены."
    if request.form.get("website"):
        # Поле-приманка заполняют только роботы: отвечаем как при успехе
        flash(thanks, f"survey-{survey.key}")
        return redirect(back)
    answers, errors = surveys.parse(survey, request.form)
    if stand_closed():
        errors = [STAND_CLOSED_TEXT]
    if not errors:
        interval = current_app.config["SURVEY_INTERVAL_SECONDS"]
        wait = interval - throttle.seconds_since(_survey_key(survey))
        if wait > 0:
            errors = [f"Анкета уже отправлена. Попробуйте ещё раз через {math.ceil(wait)} с."]
        else:
            # Пауза отмечается до сохранения: так два одновременных запроса не пройдут оба
            throttle.hit(_survey_key(survey), interval)
    if errors:
        state = {"key": survey.key, "errors": errors, "values": answers}
        return _render_page(slug, survey_state=state)
    row = SurveyResponse(survey=survey.key, answers=surveys.dumps(answers))
    db.session.add(row)
    db.session.commit()
    mailer.deliver_survey_later(row.id)
    flash(thanks, f"survey-{survey.key}")
    return redirect(back)


# Поиск
@bp.route("/poisk")
def search():
    query = (request.args.get("q") or "").strip()
    found = {"events": [], "news": [], "pages": [], "collectives": []}
    if query:
        like = query
        found["events"] = (
            cards().filter(
                Event.is_published.is_(True),
                or_(utils.like_ci(Event.title, like), utils.like_ci(Event.description, like),
                    utils.like_ci(Event.performers, like)),
            )
            .order_by(Event.starts_at.desc())
            .limit(SEARCH_LIMIT)
            .all()
        )
        found["news"] = (
            News.query.filter(
                News.is_published.is_(True),
                or_(utils.like_ci(News.title, like), utils.like_ci(News.content, like), utils.like_ci(News.lead, like)),
            )
            .order_by(News.published_at.desc())
            .limit(SEARCH_LIMIT)
            .all()
        )
        found["pages"] = (
            Page.query.filter(
                Page.is_published.is_(True),
                or_(utils.like_ci(Page.title, like), utils.like_ci(Page.content, like)),
            )
            .limit(SEARCH_LIMIT)
            .all()
        )
        found["collectives"] = (
            Collective.query.filter(
                Collective.is_published.is_(True),
                or_(utils.like_ci(Collective.name, like), utils.like_ci(Collective.description, like)),
            )
            .limit(SEARCH_LIMIT)
            .all()
        )
    return render_template("public/search.html", query=query, **found)


# Служебное
@bp.route("/sitemap.xml")
def sitemap():
    urls = [(u, None) for u in ("/", "/afisha", "/kollektivy", "/novosti",
                                "/dokumenty", "/obrashcheniya", "/karta-sajta")]
    # Адрес строится из slug, дата изменения подсказывает поисковику,
    # что переобходить. У записей, созданных до появления поля updated_at,
    # берётся дата создания или публикации. Концерты старше года не включаем.
    archive_border = utils.now_msk() - timedelta(days=SITEMAP_ARCHIVE_DAYS)
    sources = (
        (Event, "/afisha/", func.coalesce(Event.updated_at, Event.created_at),
         Event.starts_at >= archive_border),
        (Collective, "/kollektivy/", Collective.updated_at, None),
        (News, "/novosti/", func.coalesce(News.updated_at, News.published_at), None),
        (Page, "/info/", Page.updated_at, None),
    )
    # Страницы со списком документов без единого документа («Документы пока не загружены»)
    # поисковику не нужны; страница анкет НОК нужна и без документов
    with_documents = {
        category for (category,) in db.session.query(Document.category).filter(
            Document.is_published.is_(True), Document.news_id.is_(None)).distinct()
    }
    for model, prefix, changed, condition in sources:
        q = db.session.query(model.slug, changed).filter(model.is_published.is_(True))
        if model is Page:
            q = db.session.query(Page.slug, changed, Page.template, Page.title).filter(
                Page.is_published.is_(True))
        if condition is not None:
            q = q.filter(condition)
        for slug, when, *page in q:
            if model is Page:
                template, title = page
                if prefix + slug in MOVED_PAGES:
                    continue
                if template in ("documents", "documents_years") and title not in with_documents:
                    continue
            urls.append((prefix + slug, when))
    urls += [(f.url, None) for f in Festival.query.order_by(Festival.sort)]
    body = render_template("public/sitemap.xml", urls=urls, host=site_url())
    resp = make_response(body)
    resp.headers["Content-Type"] = "application/xml; charset=utf-8"
    return resp


@bp.route("/favicon.ico")
def favicon():
    """Значок по привычному адресу: поисковики и старые браузеры просят его в корне сайта."""
    return send_from_directory(current_app.static_folder, "favicon.ico", max_age=7 * 24 * 3600)


@bp.route("/robots.txt")
def robots():
    if current_app.config["SITE_NOINDEX"]:
        # Тестовая копия сайта: обход разрешён, чтобы робот увидел запрет индексации
        # (заголовок X-Robots-Tag и meta robots); с «Disallow: /» он его не прочитал бы
        body = "User-agent: *\nAllow: /\n"
    else:
        # Закрыты служебные адреса: панель, результаты поиска (бесконечное
        # число страниц) и куски разметки, которые подгружает скрипт
        body = (
            "User-agent: *\n"
            "Disallow: /admin\n"
            "Disallow: /poisk\n"
            "Disallow: /kartochki-afishi\n"
            "Disallow: /marshrut\n"
            "Disallow: /csp-report\n"
            # Яндекс склеивает адреса, отличающиеся только этими параметрами
            "Clean-param: day&from&to&venue&category&price&sort&q&pushkin&benefits&new&archive /afisha\n"
            "Clean-param: utm_source&utm_medium&utm_campaign&utm_content&utm_term&yclid&gclid\n"
            f"Sitemap: {site_url('/sitemap.xml')}\n"
        )
    resp = make_response(body)
    resp.headers["Content-Type"] = "text/plain; charset=utf-8"
    return resp
