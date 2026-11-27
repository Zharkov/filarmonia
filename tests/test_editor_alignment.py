"""Проверка выравнивания Jodit от формы редактирования до публичной страницы."""
from filarmonia.models import Page, db


def publish_editor_html(app, admin, content):
    title = "Проверка выравнивания"
    slug = "proverka-vyravnivaniya"
    original = "Исходный текст страницы"
    with app.app_context():
        page = Page(title=title, slug=slug, content=original, is_published=False)
        db.session.add(page)
        db.session.commit()
        edit_url = f"/admin/pages/{page.id}"
        public_url = page.url

    saved = admin.post(edit_url, data={
        "title": title, "slug": slug, "content": content, "publish": "1",
    })
    assert saved.status_code == 302 and saved.location == edit_url

    response = app.test_client().get(public_url)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert original not in html
    return html


def test_page_preserves_editor_alignment(app, admin):
    fragments = [
        '<p style="text-align: right;">Абзац вправо</p>',
        '<p style="text-align: center;">Абзац по центру</p>',
        '<div style="text-align: justify;">Блок по ширине</div>',
    ]
    html = publish_editor_html(app, admin, "".join(fragments))
    for fragment in fragments:
        assert fragment in html
