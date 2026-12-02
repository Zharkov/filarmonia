"""Ссылки стандартных и добавленных страниц в подвале."""
import re

from conftest import text

from filarmonia import reset_site_data
from filarmonia.models import db, Page


def test_footer_page_with_flag(app, admin):
    """Страница с show_in_footer=True появляется в колонке подвала."""
    admin.post("/admin/pages/new", data={
        "title": "Пользовательское соглашение",
        "is_published": "1",
        "show_in_footer": "1",
    })
    with app.app_context():
        assert db.session.get(Page, Page.query.first().id).show_in_footer
    html = text(app.test_client().get("/"))
    assert "Пользовательское соглашение" in html


def test_footer_page_without_flag_not_shown(app, admin):
    """Страница без флага show_in_footer не появляется в подвале."""
    admin.post("/admin/pages/new", data={
        "title": "Об учреждении",
        "is_published": "1",
    })
    with app.app_context():
        page = Page.query.filter_by(title="Об учреждении").first()
        assert not page.show_in_footer
    html = text(app.test_client().get("/"))
    assert "Об учреждении" not in html


def test_unpublished_footer_page_not_shown(app, admin):
    """Черновик с show_in_footer=True не появляется в подвале."""
    admin.post("/admin/pages/new", data={
        "title": "Черновик-документ",
        "publish": "0",
        "show_in_footer": "1",
    })
    html = text(app.test_client().get("/"))
    assert "Черновик-документ" not in html


def _footer_links(client):
    response = client.get("/")
    assert response.status_code == 200
    footer = text(response).split('<footer class="footer">', 1)[1].split("</footer>", 1)[0]
    return re.findall(r'<a\b[^>]*\bhref="([^"]+)"', footer)


def test_appeals_link_hidden_from_footer(app, admin):
    """Галочка у старой страницы приёмной не возвращает ссылку в подвал."""
    response = admin.post("/admin/pages/new", data={
        "title": "Интернет-приёмная",
        "slug": "internet-priemnaya",
        "publish": "1",
        "show_in_footer": "1",
    })
    assert response.status_code == 302

    client = app.test_client()
    footer_links = _footer_links(client)
    assert "/obrashcheniya" not in footer_links
    assert "/info/internet-priemnaya" not in footer_links
    assert 'href="/obrashcheniya">Интернет-приёмная</a>' in text(client.get("/karta-sajta"))
    form = client.get("/obrashcheniya")
    assert form.status_code == 200
    assert 'action="/obrashcheniya"' in text(form)
    old_url = client.get("/info/internet-priemnaya")
    assert old_url.status_code == 301 and old_url.headers["Location"] == "/obrashcheniya"


def test_footer_links_only_to_published_standard_pages(app):
    """Стандартные страницы появляются после публикации без галочки добавления."""
    slugs = (
        "pushkinskaya-karta", "lgotnoe-poseschenie", "pravila-posescheniya",
        "protivodeystvie-korrupcii", "nezavisimaya-ocenka-kachestva",
        "kontakty-i-shema-proezda", "politika-konfidencialnosti",
        "obrabotka-personalnyh-dannyh",
    )
    page_links = {f"/info/{slug}" for slug in slugs}
    reset_site_data()
    client = app.test_client()
    initial_links = _footer_links(client)
    assert page_links.isdisjoint(initial_links)
    assert {
        "/afisha", "/kollektivy", "/novosti", "/dokumenty", "/karta-sajta",
        "https://www.gosuslugi.ru", "https://bus.gov.ru",
    }.issubset(initial_links)

    with app.app_context():
        db.session.add_all(
            Page(title=slug, slug=slug, is_published=True, show_in_footer=False) for slug in slugs
        )
        db.session.commit()
    reset_site_data()

    footer_links = _footer_links(client)
    assert page_links.issubset(footer_links)
    assert all(client.get(url).status_code == 200 for url in page_links)


def test_standard_footer_link_refreshes_after_admin_actions(app, admin, monkeypatch):
    """Снятие публикации и удаление сразу убирают ссылку после прогрева кэша."""
    data = {
        "title": "Правила посещения",
        "slug": "pravila-posescheniya",
        "publish": "1",
        "show_in_footer": "1",
    }
    assert admin.post("/admin/pages/new", data=data).status_code == 302
    with app.app_context():
        page_id = Page.query.filter_by(slug=data["slug"]).one().id

    monkeypatch.setitem(app.config, "TESTING", False)
    client = app.test_client()
    url = "/info/pravila-posescheniya"
    edit_url = f"/admin/pages/{page_id}"
    assert _footer_links(client).count(url) == 1

    assert admin.post(edit_url, data={**data, "publish": "0"}).status_code == 302
    assert url not in _footer_links(client)
    assert client.get(url).status_code == 404

    assert admin.post(edit_url, data=data).status_code == 302
    assert _footer_links(client).count(url) == 1

    assert admin.post(f"{edit_url}/delete").status_code == 302
    assert url not in _footer_links(client)
    assert client.get(url).status_code == 404
    reset_site_data()


def test_standard_footer_link_updates_after_slug_change(app, admin):
    """После смены адреса подвал ведёт сразу на страницу."""
    data = {"title": "Правила посещения", "slug": "pravila-posescheniya", "publish": "1"}
    assert admin.post("/admin/pages/new", data=data).status_code == 302
    with app.app_context():
        page_id = Page.query.filter_by(slug=data["slug"]).one().id

    client = app.test_client()
    old_url = "/info/pravila-posescheniya"
    new_url = "/info/pravila-dlya-zriteley"
    assert old_url in _footer_links(client)

    response = admin.post(f"/admin/pages/{page_id}", data={**data, "slug": "pravila-dlya-zriteley"})
    assert response.status_code == 302

    footer_links = _footer_links(client)
    assert old_url not in footer_links
    assert footer_links.count(new_url) == 1
    redirect = client.get(old_url)
    assert redirect.status_code == 301 and redirect.headers["Location"] == new_url
    assert client.get(new_url).status_code == 200
