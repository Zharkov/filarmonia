"""Удаление одиночного изображения через сохранение карточки."""
from io import BytesIO
from pathlib import Path

import pytest

from filarmonia.models import Collective, News, db
from filarmonia.utils import FULL_CROP


@pytest.mark.parametrize(("model", "section", "title_field", "image_field"), [
    (News, "news", "title", "image"),
    (Collective, "collectives", "name", "logo"),
])
def test_image_removal_waits_for_successful_save(app, admin, model, section, title_field, image_field):
    image = Path(app.config["UPLOAD_FOLDER"]) / "current.png"
    image.write_bytes(b"existing image")
    crop_fields = ("crop_x", "crop_y", "crop_w", "crop_h", "crop_ratio")
    initial_crop = (0.1, 0.1, 0.8, 0.8, "1:1")
    with app.app_context():
        item = model(slug="sample", **{title_field: "Карточка", image_field: image.name})
        for field, value in zip(crop_fields, initial_crop):
            setattr(item, field, value)
        db.session.add(item)
        db.session.commit()
        url = f"/admin/{section}/{item.id}"
        item_id = item.id

    removal = {f"{image_field}_remove": "1", "focal_x": "0.1", "focal_y": "0.1"}
    invalid = admin.post(url, data={
        **removal, title_field: "Карточка", image_field: (BytesIO(b"invalid"), "file.exe"),
    })
    assert invalid.status_code == 200
    assert image.is_file()
    with app.app_context():
        item = db.session.get(model, item_id)
        assert getattr(item, image_field) == image.name
        assert tuple(getattr(item, field) for field in crop_fields) == initial_crop

    saved = admin.post(url, data={**removal, title_field: "Карточка"})
    assert saved.status_code == 302
    assert not image.exists()
    with app.app_context():
        item = db.session.get(model, item_id)
        assert getattr(item, image_field) == ""
        assert tuple(getattr(item, field) for field in crop_fields) == FULL_CROP
        assert (item.focal_x, item.focal_y) == (0.5, 0.5)
