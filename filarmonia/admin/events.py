"""Афиша: события, их копии, всплывающие баннеры на афише и изменения в афише."""
from datetime import datetime

from flask import render_template, request, redirect, url_for, flash, g, abort

from ..models import (
    db, Event, EventBadge, MediaItem, Collective, Venue, Category, Festival, AfishaNotice, NOTICE_KINDS,
    Setting, EVENT_STATUSES,
)
from .. import utils
from . import bp
from .common import (
    BAD_URL_TEXT, CONTROL_CHARS, after_save, apply_crop, delete_record, edited, focal_pair,
    get_or_404, keep_old_address, log, login_required, paginated, publish_choice,
    rebuild_crop, release_files, replace_file, rich, safe_url, save, search_text, set_seo, sorted_by,
    status_note, touch, unique_slug, uploaded_name,
)


# Афиша
@bp.route("/events")
@login_required
def events():
    q = Event.query.options(db.joinedload(Event.venue), db.selectinload(Event.media))
    a = request.args
    search = search_text()
    if search:
        q = q.filter(utils.like_ci(Event.title, search))
    scope = a.get("scope", "upcoming")
    if scope == "upcoming":
        q = q.filter(Event.starts_at >= utils.now_msk())
    elif scope == "past":
        q = q.filter(Event.starts_at < utils.now_msk())
    if utils.parse_int(a.get("venue")):
        q = q.filter(Event.venue_id == utils.parse_int(a.get("venue")))
    if utils.parse_int(a.get("category")):
        q = q.filter(Event.category_id == utils.parse_int(a.get("category")))
    if a.get("status") in ("on", "off"):
        q = q.filter(Event.is_published.is_(a.get("status") == "on"))
    mark = a.get("mark")
    if mark == "pushkin":
        q = q.filter(Event.show_pushkin.is_(True))
    elif mark == "benefits":
        q = q.filter(Event.show_benefits.is_(True))
    elif mark == "new":
        q = q.filter(Event.is_new.is_(True))

    # Предстоящие удобнее читать от ближайших, прошедшие — от последних
    q, sorting = sorted_by(
        q,
        {"date": Event.starts_at, "title": Event.title, "venue": Venue.name,
         "price": Event.price_min, "status": Event.is_published},
        default="date", default_dir="asc" if scope == "upcoming" else "desc",
        joins={"venue": Event.venue}, tiebreak=Event.starts_at,
    )
    return render_template(
        "admin/events.html", items=paginated(q), scope=scope, search=search, sorting=sorting,
        venues=Venue.query.order_by(Venue.name).all(),
        categories=Category.query.order_by(Category.sort).all(),
    )


@bp.route("/events/new", methods=["GET", "POST"])
@bp.route("/events/<int:event_id>", methods=["GET", "POST"])
@login_required
def event_form(event_id=None):
    ev = get_or_404(Event, event_id) if event_id else Event(starts_at=utils.now_msk(), is_published=False)

    if request.method == "POST":
        f = request.form
        was_published = bool(ev.id and ev.is_published)
        old_url = ev.url if ev.id else ""
        ev.title = f.get("title", "").strip()
        old_files = []
        try:
            if not ev.title:
                raise ValueError("Укажите название события.")

            ev.slug = unique_slug(Event, ev.title, ev, f.get("slug"))
            ev.starts_at = utils.parse_dt(f.get("starts_at")) or ev.starts_at or utils.now_msk()
            ev.duration_min = utils.parse_int(f.get("duration_min"))
            ev.age_limit = f.get("age_limit", "").strip()
            ev.is_free = bool(f.get("is_free"))
            # Бесплатный концерт без цены: прежние цифры не должны спорить с отметкой
            ev.price_min = None if ev.is_free else utils.parse_int(f.get("price_min"))
            ev.price_max = None if ev.is_free else utils.parse_int(f.get("price_max"))
            status = f.get("status") or ev.status or "scheduled"
            if status not in dict(EVENT_STATUSES):
                raise ValueError("Неизвестный статус концерта.")
            ev.status = status
            # Прежняя дата нужна только перенесённому концерту
            ev.previous_starts_at = utils.parse_dt(f.get("previous_starts_at")) if status == "rescheduled" else None
            set_seo(ev, f)
            ev.venue_id = utils.parse_int(f.get("venue_id"))
            ev.category_id = utils.parse_int(f.get("category_id"))
            ev.annotation = f.get("annotation", "").strip()
            ev.description = rich("description")
            ev.performers = rich("performers")
            ev.organizer = f.get("organizer", "").strip()
            ticket_url = safe_url(f.get("ticket_url"))
            if ticket_url is None:
                raise ValueError("Ссылка на билеты: " + BAD_URL_TEXT[0].lower() + BAD_URL_TEXT[1:])
            ev.ticket_url = ticket_url
            ev.yandex_id = utils.yandex_session_id(f.get("yandex_id", ""),
                                                   Setting.get("yandex_session_prefix", utils.YANDEX_PREFIX))
            ev.tickets_left = f.get("tickets_left", "").strip()
            # Код виджета вставляется на страницу как есть — его правит только администратор
            if g.user.is_admin:
                ev.hall_widget = f.get("hall_widget", "").strip()
            ev.show_media = bool(f.get("show_media"))
            ev.show_pushkin = bool(f.get("show_pushkin"))
            ev.pushkin_text = rich("pushkin_text")
            ev.show_benefits = bool(f.get("show_benefits"))
            ev.benefits_text = rich("benefits_text")
            ev.is_published = publish_choice(ev)
            ev.is_new = bool(f.get("is_new"))
            ev.is_featured = bool(f.get("is_featured"))

            chosen = [utils.parse_int(i) for i in f.getlist("collectives")]
            ev.collectives = Collective.query.filter(Collective.id.in_(chosen)).all() if chosen else []
            chosen = [utils.parse_int(i) for i in f.getlist("festivals")]
            ev.festivals = Festival.query.filter(Festival.id.in_(chosen)).all() if chosen else []
            # Площадка и связи лежат в других таблицах: без этого updated_at мог бы не измениться
            if ev.id:
                ev.updated_at = utils.utcnow()
            # Точки фокуса афиши и горизонтального фото
            ev.poster_fx, ev.poster_fy = focal_pair(f, "poster_fx", "poster_fy")
            ev.cover_fx, ev.cover_fy = focal_pair(f, "cover_fx", "cover_fy")

            # Кадр горизонтального фото карточки. Афишу не кадрируем: на странице
            # события она показывается целиком (object-fit: contain), а серверный кадр
            # обрезал бы текст макета. Рамку афиши в панели не задают.
            # Явное удаление: новая загрузка важнее отметки «удалить»
            poster_loaded = uploaded_name("poster")
            if f.get("poster_remove") and not poster_loaded:
                old_files.append(ev.poster or "")
                ev.poster = ""
            else:
                old_files += replace_file(ev, "poster", poster_loaded)

            new_cover = uploaded_name("cover")
            cover_removed = bool(f.get("cover_remove") and not new_cover)
            if cover_removed:
                old_files.append(ev.cover or "")
                ev.cover = ""
            # Кадр читается и при удалении, чтобы setattr не остались в сессии
            cover_rect, cover_rebuild = apply_crop(
                ev, f, "cover_crop", reloaded=bool(new_cover) or cover_removed
            )
            old_files += replace_file(ev, "cover", new_cover)
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("admin/event_form.html", ev=ev, unsaved=True, **_event_refs())

        moved = keep_old_address(ev, old_url, was_published)
        save(ev, "Событие сохранено." + status_note(ev, was_published) + moved)
        release_files(old_files)
        if cover_rebuild and ev.cover:
            rebuild_crop(ev.cover, cover_rect)
        return after_save(ev, url_for("admin.event_form", event_id=ev.id))

    return render_template("admin/event_form.html", ev=ev, **_event_refs())


def _event_refs():
    return {
        "venues": Venue.query.order_by(Venue.name).all(),
        "categories": Category.query.order_by(Category.sort).all(),
        "all_collectives": Collective.query.order_by(Collective.name).all(),
        "all_festivals": Festival.query.order_by(Festival.sort, Festival.name).all(),
        "positions": [
            ("top-left", "Сверху слева"), ("top-right", "Сверху справа"),
            ("bottom-left", "Снизу слева"), ("bottom-right", "Снизу справа"),
        ],
        "styles": [("brick", "Красный"), ("gold", "Золотой"), ("ink", "Тёмный"), ("light", "Светлый")],
        "statuses": EVENT_STATUSES,
    }


# Поля, которые не переносятся в копию события
NOT_COPIED = {"id", "slug", "created_at", "updated_at", "is_published"}


@bp.route("/events/<int:event_id>/copy", methods=["POST"])
@login_required
def event_copy(event_id):
    """Копия события для повторной программы: всё, кроме даты, переносится.

    Копия создаётся скрытой — чтобы на сайт не попал концерт с той же
    датой, пока редактор её не поменял. Фото и видео у копии общие с
    оригиналом: файлы не дублируются на диске.
    """
    ev = get_or_404(Event, event_id)
    copy = Event(**{
        c.name: getattr(ev, c.name) for c in Event.__table__.columns if c.name not in NOT_COPIED
    })
    copy.is_published = False
    # Повторная программа — новый концерт «по плану», даже если оригинал отменили или перенесли
    copy.status = "scheduled"
    copy.previous_starts_at = None
    copy.slug = unique_slug(Event, ev.title, copy)
    copy.collectives = list(ev.collectives)
    copy.badges = [
        EventBadge(text=b.text, hint=b.hint, url=b.url, position=b.position, style=b.style,
                   icon=b.icon, sort=b.sort)
        for b in ev.badges
    ]
    copy.media = [
        MediaItem(kind=m.kind, file=m.file, url=m.url, embed=m.embed, preview=m.preview,
                  title=m.title, sort=m.sort)
        for m in ev.media
    ]
    db.session.add(copy)
    # Фестивали — после add: иначе автосохранение при чтении связей ругается
    # на копию, которой ещё нет в сессии
    copy.festivals = list(ev.festivals)
    db.session.flush()
    log("copy", copy, details=f"копия события № {ev.id}")
    db.session.commit()
    flash("Копия сохранена как черновик и на сайте не отображается. Укажите дату и время, затем нажмите «Опубликовать».", "ok")
    return redirect(url_for("admin.event_form", event_id=copy.id))


# Всплывающие баннеры на афише
@bp.route("/events/<int:event_id>/badges", methods=["POST"])
@login_required
def badge_add(event_id):
    """Добавляет баннер на афишу, а с полем id — сохраняет правку существующего."""
    ev = get_or_404(Event, event_id)
    f = request.form
    badge_id = utils.parse_int(f.get("id"))
    badge = get_or_404(EventBadge, badge_id) if badge_id else EventBadge(event_id=ev.id)
    if badge.event_id != ev.id:
        abort(404)
    text = f.get("text", "").strip()
    url = safe_url(f.get("url"))
    if url is None:
        flash(BAD_URL_TEXT, "error")
        text = ""
    elif not text:
        flash("У баннера должна быть надпись.", "error")
    if not text:
        back = url_for("admin.event_form", event_id=ev.id, edit_badge=badge_id) if badge_id \
            else url_for("admin.event_form", event_id=ev.id)
        return redirect(back + "#badges")
    badge.text = text
    badge.hint = f.get("hint", "").strip()
    badge.url = url
    badge.position = f.get("position", "top-left")
    badge.style = f.get("style", "brick")
    badge.sort = utils.parse_int(f.get("sort"), badge.sort or 100)
    if badge_id is None:
        db.session.add(badge)
    log("update" if badge_id else "create", badge, details=f"событие «{ev.title}»")
    touch(Event, ev.id)
    db.session.commit()
    flash("Баннер сохранён." if badge_id else "Баннер добавлен.", "ok")
    return redirect(url_for("admin.event_form", event_id=ev.id) + "#badges")


@bp.route("/badges/<int:badge_id>/delete", methods=["POST"])
@login_required
def badge_delete(badge_id):
    badge = get_or_404(EventBadge, badge_id)
    event_id = badge.event_id
    log("delete", badge)
    touch(Event, event_id)
    db.session.delete(badge)
    db.session.commit()
    return redirect(url_for("admin.event_form", event_id=event_id) + "#badges")


@bp.route("/events/<int:item_id>/delete", methods=["POST"])
@login_required
def event_delete(item_id):
    return delete_record(Event, item_id, "admin.events", "Событие удалено.")


# Изменения в афише
def notice_link(value: str) -> str:
    """Ссылка из объявления: адрес на сайте «/afisha/…» или полный «https://…».

    Остальное (в том числе «javascript:») отбрасывается: ссылка выводится
    посетителям на главной.
    """
    value = (value or "").strip()
    if CONTROL_CHARS.search(value):
        return ""
    if value.startswith("/") and not value.startswith(("//", "/\\")):
        return value
    if value.startswith(("https://", "http://")):
        return value
    return ""


def notice_needs_status(notice) -> bool:
    """Отмена или перенос привязаны к концерту, у которого статус всё ещё «По плану»."""
    return bool(notice.kind in ("cancel", "move") and notice.event
                and (notice.event.status or "scheduled") == "scheduled")


@bp.route("/notices", methods=["GET", "POST"])
@login_required
def notices():
    if request.method == "POST" and "notices_title" in request.form:
        Setting.set("notices_title", request.form["notices_title"].strip()[:120])
        log("update", object_type="settings", details="заголовок окна «Изменения в афише»")
        db.session.commit()
        flash("Заголовок окна сохранён.", "ok")
        return redirect(url_for("admin.notices"))
    if request.method == "POST":
        f = request.form
        item_id = utils.parse_int(f.get("id"))
        item = get_or_404(AfishaNotice, item_id) if item_id else AfishaNotice()
        item.kind = f.get("kind") if f.get("kind") in dict(NOTICE_KINDS) else "other"
        item.text = f.get("text", "").strip()[:500]
        item.url = notice_link(f.get("url"))
        event_id = utils.parse_int(f.get("event_id"))
        item.event = db.session.get(Event, event_id) if event_id else None
        until = utils.parse_date(f.get("show_until"))
        # Срок не указан, но выбран концерт — запись видна до дня концерта
        if not until and item.event:
            until = item.event.starts_at.date()
        # «Показывать до» включительно: запись видна весь этот день
        item.show_until = datetime.combine(until, datetime.max.time().replace(microsecond=0)) if until else None
        item.sort = utils.parse_int(f.get("sort"), 100)
        item.is_published = bool(f.get("is_published"))
        if not item.text:
            db.session.rollback()
            flash("Напишите текст изменения.", "error")
            return redirect(url_for("admin.notices", edit=item_id) if item_id else url_for("admin.notices"))
        if f.get("url", "").strip() and not item.url:
            flash("Ссылка не сохранена: она должна начинаться с «/» или с «https://».", "error")
        save(item, "Изменение в афише сохранено.")
        if notice_needs_status(item):
            # Статус концерта молча не меняем: редактор решает сам
            flash("Поменяйте статус концерта на странице события: сейчас он «По плану», "
                  "и на странице концерта отмены или переноса не видно.", "error")
        return redirect(url_for("admin.notices"))

    items = AfishaNotice.query.order_by(AfishaNotice.sort, AfishaNotice.id.desc()).all()
    edit = edited(AfishaNotice)
    # Выбор концерта: предстоящие, плюс уже связанный, даже если он прошёл
    today = datetime.combine(utils.now_msk().date(), datetime.min.time())
    events = Event.query.filter(Event.starts_at >= today).order_by(Event.starts_at).all()
    if edit and edit.event and edit.event not in events:
        events.insert(0, edit.event)
    return render_template("admin/notices.html", items=items, kinds=NOTICE_KINDS, events=events,
                           active_ids={n.id for n in AfishaNotice.active()},
                           need_status={n.id for n in items if notice_needs_status(n)},
                           title=Setting.get("notices_title"), edit=edit)


@bp.route("/notices/<int:item_id>/delete", methods=["POST"])
@login_required
def notice_delete(item_id):
    return delete_record(AfishaNotice, item_id, "admin.notices", "Изменение удалено.")
