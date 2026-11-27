"""Оформление: меню, документы, баннеры, перенаправления, площадки и жанры."""
import re
from urllib.parse import urlsplit

from flask import render_template, request, redirect, url_for, flash, g, abort
from sqlalchemy.orm import aliased

from ..models import (
    db, Event, Page, MenuItem, Document, Banner, Venue, Category, Festival, Redirect, ROUTE_TAGS,
    DOCUMENT_TEMPLATES, event_festivals,
)
from .. import utils
from . import bp
from .common import (
    BAD_URL_TEXT, delete_record, edited, get_or_404, log, login_required, release_files, replace_file,
    rich, safe_url, save, search_text, sorted_by, unique_slug, uploaded_name,
)


BANNER_PLACES = [
    ("partners", "Лента баннеров на главной"),
    ("footer", "Подвал"),
]

# «16:9», «1:1», «4:3» — два целых числа, каждое до 3 знаков
BANNER_RATIO_RE = re.compile(r"[0-9]{1,3}:[0-9]{1,3}")


# Меню
@bp.route("/menu", methods=["GET", "POST"])
@login_required
def menu():
    if request.method == "POST":
        f = request.form
        item_id = utils.parse_int(f.get("id"))
        item = get_or_404(MenuItem, item_id) if item_id else MenuItem()
        url = safe_url(f.get("url"))
        if url is None:
            flash(BAD_URL_TEXT, "error")
            return redirect(url_for("admin.menu", edit=item_id) if item_id else url_for("admin.menu"))
        item.title = f.get("title", "").strip()
        item.url = url
        item.page_id = utils.parse_int(f.get("page_id"))
        parent_id = utils.parse_int(f.get("parent_id"))
        # Пункт не может быть подпунктом самого себя
        item.parent_id = parent_id if parent_id != item.id else None
        item.sort = utils.parse_int(f.get("sort"), 100)
        item.is_published = bool(f.get("is_published"))
        if not item.title:
            flash("У пункта меню должно быть название.", "error")
            return redirect(url_for("admin.menu", edit=item_id) if item_id else url_for("admin.menu"))
        save(item, "Меню обновлено.")
        return redirect(url_for("admin.menu"))

    q = MenuItem.query.options(db.joinedload(MenuItem.page), db.joinedload(MenuItem.parent))
    a = request.args
    search = search_text()
    if search:
        q = q.filter(utils.like_ci(MenuItem.title, search))
    level = a.get("level")
    if level == "top":
        q = q.filter(MenuItem.parent_id.is_(None))
    elif utils.parse_int(level):
        q = q.filter(MenuItem.parent_id == utils.parse_int(level))
    if a.get("status") in ("on", "off"):
        q = q.filter(MenuItem.is_published.is_(a.get("status") == "on"))
    parent = aliased(MenuItem)
    q, sorting = sorted_by(
        q, {"sort": MenuItem.sort, "title": MenuItem.title, "parent": parent.title,
            "status": MenuItem.is_published},
        default="sort", joins={"parent": (parent, MenuItem.parent_id == parent.id)},
        tiebreak=MenuItem.title,
    )
    return render_template(
        "admin/menu.html", items=q.all(), search=search, sorting=sorting, edit=edited(MenuItem),
        # Список родителей для формы и фильтра — всегда полный, без учёта фильтров
        top_items=MenuItem.query.filter_by(parent_id=None).order_by(MenuItem.sort).all(),
        pages=Page.query.order_by(Page.title).all(),
    )


# Документы
@bp.route("/documents", methods=["GET", "POST"])
@login_required
def documents():
    if request.method == "POST":
        f = request.form
        item_id = utils.parse_int(f.get("id"))
        item = get_or_404(Document, item_id) if item_id else Document()
        if item.news_id:
            abort(404)
        back = url_for("admin.documents", edit=item_id) if item_id else url_for("admin.documents")
        url = safe_url(f.get("url"))
        if url is None:
            flash(BAD_URL_TEXT, "error")
            return redirect(back)
        item.title = f.get("title", "").strip()
        item.category = f.get("category", "").strip() or "Прочее"
        item.year = utils.parse_int(f.get("year"))
        item.doc_date = utils.parse_date(f.get("doc_date"))
        item.url = url
        item.sort = utils.parse_int(f.get("sort"), 100)
        item.is_published = bool(f.get("is_published"))
        try:
            old_files = replace_file(item, "file", uploaded_name("file", ("doc", "image")))
            if old_files or (item.file and not item.size_kb):
                item.size_kb = utils.file_size_kb(item.file)
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "error")
            return redirect(back)
        if not item.title:
            db.session.rollback()
            flash("Укажите название документа.", "error")
            return redirect(back)
        save(item, "Документ сохранён.")
        release_files(old_files)
        return redirect(url_for("admin.documents"))

    # Приложения к новостям правятся в форме новости
    q = Document.query.filter(Document.news_id.is_(None))
    a = request.args
    search = search_text()
    if search:
        q = q.filter(utils.like_ci(Document.title, search))
    if a.get("category"):
        q = q.filter(Document.category == a.get("category"))
    if utils.parse_int(a.get("year")):
        q = q.filter(Document.year == utils.parse_int(a.get("year")))
    if a.get("status") in ("on", "off"):
        q = q.filter(Document.is_published.is_(a.get("status") == "on"))
    q, sorting = sorted_by(
        q, {"category": Document.category, "title": Document.title, "year": Document.year,
            "size": Document.size_kb, "sort": Document.sort, "status": Document.is_published},
        default="category", tiebreak=Document.sort,
    )
    # Разделы для выбора — страницы со списком документов. Категории без такой
    # страницы тоже остаются в списке, чтобы при правке документ не терял свою
    sections = [p.title for p in Page.query.filter(Page.template.in_(DOCUMENT_TEMPLATES))
                .order_by(Page.sort, Page.title)]
    used = [c for (c,) in db.session.query(Document.category).filter(Document.news_id.is_(None))
            .distinct().order_by(Document.category) if c]
    categories = sections + [c for c in used if c not in sections]
    years = [y for (y,) in db.session.query(Document.year).filter(Document.news_id.is_(None))
             .distinct().order_by(Document.year.desc()) if y]
    return render_template("admin/documents.html", items=q.all(), search=search, sorting=sorting,
                           categories=categories, sections=sections, years=years,
                           edit=edited(Document))


# Баннеры
@bp.route("/banners", methods=["GET", "POST"])
@login_required
def banners():
    if request.method == "POST":
        f = request.form
        item_id = utils.parse_int(f.get("id"))
        item = get_or_404(Banner, item_id) if item_id else Banner()
        back = url_for("admin.banners", edit=item_id) if item_id else url_for("admin.banners")
        url = safe_url(f.get("url"))
        if url is None:
            flash(BAD_URL_TEXT, "error")
            return redirect(back)
        item.title = f.get("title", "").strip()
        item.url = url
        item.place = f.get("place") if f.get("place") in dict(BANNER_PLACES) else "partners"
        item.sort = utils.parse_int(f.get("sort"), 100)
        item.is_published = bool(f.get("is_published"))
        # Соотношение сторон: «16:9», «1:1» — либо пусто (ширина плитки прежняя).
        # Числа от 1 до 3 знаков: с длинным значением поле уехало бы за сетку формы.
        ar = (f.get("aspect_ratio") or "").strip()
        if ar and not BANNER_RATIO_RE.fullmatch(ar):
            flash("Соотношение сторон — два числа через двоеточие, например 16:9.", "error")
            return redirect(back)
        item.aspect_ratio = ar
        # Как картинка стоит в плитке: заполнить (cover) либо вписать (contain)
        dm = f.get("display_mode", "cover")
        item.display_mode = dm if dm in ("cover", "contain") else "cover"
        try:
            old_files = replace_file(item, "image", uploaded_name("image"))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "error")
            return redirect(back)
        if not item.title:
            db.session.rollback()
            flash("Укажите название баннера.", "error")
            return redirect(back)
        save(item, "Баннер сохранён.")
        release_files(old_files)
        return redirect(url_for("admin.banners"))
    q = Banner.query
    search = search_text()
    if search:
        q = q.filter(utils.like_ci(Banner.title, search) | utils.like_ci(Banner.url, search))
    if request.args.get("place") in dict(BANNER_PLACES):
        q = q.filter(Banner.place == request.args.get("place"))
    if request.args.get("status") in ("on", "off"):
        q = q.filter(Banner.is_published.is_(request.args.get("status") == "on"))
    q, sorting = sorted_by(
        q, {"place": Banner.place, "title": Banner.title, "url": Banner.url,
            "sort": Banner.sort, "status": Banner.is_published},
        default="place", tiebreak=Banner.sort,
    )
    return render_template("admin/banners.html", items=q.all(), search=search, sorting=sorting,
                           places=BANNER_PLACES, edit=edited(Banner))


# Перенаправления со старых адресов
def redirect_source(value: str) -> str:
    """Старый адрес -> путь с параметрами: «https://old.ru/a.html?id=5» -> «/a.html?id=5»."""
    parts = urlsplit((value or "").strip())
    path = parts.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    return path + ("?" + parts.query if parts.query else "")


def redirect_loops(old_path: str, new_url: str, item) -> bool:
    """Зациклится ли цепочка перенаправлений, если правило «old_path -> new_url» будет сохранено.

    Идём по таблице так же, как сайт при запросе (сначала адрес без параметров, потом с ними);
    чужие сайты («https://…») цепочку обрывают. Петля любой длины, в том числе уже
    имеющаяся в таблице на пути, — отказ.
    """
    rules = {r.old_path: r.new_url for r in Redirect.query.all()}
    if item.id:
        rules.pop(item.old_path, None)
    rules[old_path] = new_url
    current, seen = new_url, {old_path}
    while current.startswith("/"):
        target = redirect_source(current)
        path_only = target.split("?")[0]
        if target in seen or path_only in seen:
            return True
        seen.add(target)
        current = rules.get(path_only) or rules.get(target)
        if current is None:
            return False
    return False


@bp.route("/redirects", methods=["GET", "POST"])
@login_required
def redirects():
    if request.method == "POST":
        f = request.form
        item_id = utils.parse_int(f.get("id"))
        item = get_or_404(Redirect, item_id) if item_id else Redirect(hits=0)
        old_path = redirect_source(f.get("old_path", ""))
        new_url = f.get("new_url", "").strip()
        back = url_for("admin.redirects", edit=item_id) if item_id else url_for("admin.redirects")
        taken = Redirect.query.filter(Redirect.old_path == old_path, Redirect.id != (item.id or 0)).first()
        if not f.get("old_path", "").strip() or old_path == "/":
            flash("Укажите старый адрес страницы.", "error")
        elif not (new_url.startswith("/") and not new_url.startswith("//")) and not new_url.startswith("https://"):
            flash("Новый адрес должен начинаться с «/» или с «https://».", "error")
        elif safe_url(new_url) is None:
            flash(BAD_URL_TEXT, "error")
        elif new_url.startswith("/") and redirect_loops(old_path, new_url, item):
            flash("Перенаправление зациклится: новый адрес сам ведёт обратно на старый "
                  "(возможно, через другие правила).", "error")
        elif taken:
            flash(f"Для адреса «{old_path}» перенаправление уже есть.", "error")
        else:
            item.old_path, item.new_url = old_path, new_url
            save(item, "Перенаправление сохранено.")
            return redirect(url_for("admin.redirects"))
        db.session.rollback()
        return redirect(back)

    q = Redirect.query
    search = search_text()
    if search:
        q = q.filter(utils.like_ci(Redirect.old_path, search) | utils.like_ci(Redirect.new_url, search))
    q, sorting = sorted_by(
        q, {"old": Redirect.old_path, "new": Redirect.new_url, "hits": Redirect.hits},
        default="old", tiebreak=Redirect.id,
    )
    return render_template("admin/redirects.html", items=q.all(), search=search, sorting=sorting,
                           edit=edited(Redirect))


# Площадки и жанры
@bp.route("/refs", methods=["GET", "POST"])
@login_required
def refs():
    if request.method == "POST":
        f = request.form
        item_id = utils.parse_int(f.get("id"))
        kind = f.get("kind")
        is_venue = kind == "venue"
        model = {"venue": Venue, "festival": Festival}.get(kind, Category)

        item = get_or_404(model, item_id) if item_id else model()
        item.name = f.get("name", "").strip()
        if is_venue:
            item.address = f.get("address", "").strip()
            item.description = rich("description")
            # Код карты вставляется на страницу как есть — его правит только администратор
            if g.user.is_admin:
                item.map_embed = f.get("map_embed", "").strip()
        elif model is Festival:
            item.sort = utils.parse_int(f.get("sort"), 100)
            item.description = rich("description")
        else:
            item.sort = utils.parse_int(f.get("sort"), 100)
            known = dict(ROUTE_TAGS)
            item.route_tags = ",".join(t for t in f.getlist("route_tags") if t in known)

        if item.name:
            # Адрес при правке не меняем: на него ведут ссылки фильтров афиши
            if not item.slug:
                item.slug = unique_slug(model, item.name, item, f.get("slug"))
            if is_venue and item.id:
                # Адрес площадки выводится на страницах концертов — их отметка изменения обновляется
                Event.query.filter_by(venue_id=item.id).update(
                    {"updated_at": utils.utcnow()}, synchronize_session=False)
            save(item, {Venue: "Площадка сохранена.", Festival: "Фестиваль сохранён."}.get(
                model, "Категория сохранена."))
        else:
            db.session.rollback()
            flash("Укажите название.", "error")
        return redirect(url_for("admin.refs"))
    return render_template(
        "admin/refs.html",
        venues=Venue.query.order_by(Venue.name).all(),
        categories=Category.query.order_by(Category.sort).all(),
        festivals=Festival.query.order_by(Festival.sort, Festival.name).all(),
        route_tags=ROUTE_TAGS, edit=edited(Venue),
        edit_festival=db.session.get(Festival, utils.parse_int(request.args.get("festival")) or 0),
    )


@bp.route("/refs/<kind>/<int:item_id>/delete", methods=["POST"])
@login_required
def ref_delete(kind, item_id):
    model = {"venue": Venue, "festival": Festival}.get(kind, Category)
    item = get_or_404(model, item_id)
    if model is Festival:
        used = db.session.query(event_festivals).filter(event_festivals.c.festival_id == item.id).count()
        if used:
            flash(f"«{item.name}» отмечен у событий: {used}. Сначала снимите отметку в этих событиях.", "error")
        else:
            log("delete", item)
            db.session.delete(item)
            db.session.commit()
        return redirect(url_for("admin.refs"))
    column = Event.venue_id if model is Venue else Event.category_id
    used = Event.query.filter(column == item.id).count()
    if used:
        flash(f"«{item.name}» указана у событий: {used}. Сначала укажите для них другую "
              f"{'площадку' if model is Venue else 'категорию'}.", "error")
    else:
        log("delete", item)
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for("admin.refs"))


def menu_in_use(item) -> str:
    if item.children:
        return (f"У пункта «{item.title}» есть подпункты: {len(item.children)}. "
                f"Сначала перенесите или удалите их.")
    return ""


@bp.route("/menu/<int:item_id>/delete", methods=["POST"])
@login_required
def menu_delete(item_id):
    return delete_record(MenuItem, item_id, "admin.menu", guard=menu_in_use)


@bp.route("/documents/<int:item_id>/delete", methods=["POST"])
@login_required
def document_delete(item_id):
    return delete_record(Document, item_id, "admin.documents")


@bp.route("/banners/<int:item_id>/delete", methods=["POST"])
@login_required
def banner_delete(item_id):
    return delete_record(Banner, item_id, "admin.banners")


@bp.route("/redirects/<int:item_id>/delete", methods=["POST"])
@login_required
def redirect_delete(item_id):
    return delete_record(Redirect, item_id, "admin.redirects")
