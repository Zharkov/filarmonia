"""Проверки комплекта дельта-релиза перед запуском сайта."""
from pathlib import Path
from subprocess import CompletedProcess

import pytest

from scripts import prepare_release, test_delta


def write_file(root, rel, content):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


@pytest.fixture
def delta(tmp_path):
    write_file(tmp_path, "app.py", b"new app")
    write_file(tmp_path / "backup", "app.py", b"old app")
    write_file(tmp_path / "release", "app.py", b"new app")
    return tmp_path


def forbid_copy(*args, **kwargs):
    pytest.fail("При ошибке комплектации временная сборка не должна создаваться")


def test_empty_release_fails_before_copy(tmp_path, monkeypatch, capsys):
    (tmp_path / "release" / "filarmonia").mkdir(parents=True)
    write_file(tmp_path / "backup", "app.py", b"same app")
    write_file(tmp_path, "app.py", b"same app")
    monkeypatch.setattr(test_delta.tempfile, "TemporaryDirectory", forbid_copy)

    assert test_delta.main(tmp_path) == 1
    assert "Пустой release/" in capsys.readouterr().out


@pytest.mark.parametrize("rel", [
    "migrations/versions/0025_example.py",
    "filarmonia/templates/admin/edit.html",
    "filarmonia/admin/edit.py",
])
def test_release_missing_new_file_fails_before_copy(delta, rel, monkeypatch, capsys):
    write_file(delta, rel, b"new file")
    monkeypatch.setattr(test_delta.tempfile, "TemporaryDirectory", forbid_copy)

    assert test_delta.main(delta) == 1
    output = capsys.readouterr().out
    assert "Отсутствует" in output
    assert rel in output


@pytest.mark.parametrize("stale_copy", ["backup", "release"])
def test_release_with_stale_file_fails_before_copy(delta, stale_copy, monkeypatch, capsys):
    rel = "filarmonia/admin/edit.py"
    write_file(delta, rel, b"current code")
    write_file(delta / "backup", rel, b"current code")
    write_file(delta / stale_copy, rel, b"old code")
    monkeypatch.setattr(test_delta.tempfile, "TemporaryDirectory", forbid_copy)

    assert test_delta.main(delta) == 1
    output = capsys.readouterr().out
    assert "Файл отличается от проекта" in output
    assert rel in output


def test_unexpected_migration_fails_before_copy(delta, monkeypatch, capsys):
    rel = "migrations/versions/obsolete.py"
    write_file(delta / "backup", rel, b"obsolete migration")
    monkeypatch.setattr(test_delta.tempfile, "TemporaryDirectory", forbid_copy)

    assert test_delta.main(delta) == 1
    output = capsys.readouterr().out
    assert "Лишний файл" in output
    assert rel in output


@pytest.mark.parametrize("rel", [
    ".env",
    "filarmonia.db",
    "instance/filarmonia.db",
    "filarmonia/static/uploads/user.jpg",
])
def test_runtime_data_in_release_fails_before_copy(delta, rel, monkeypatch, capsys):
    write_file(delta / "release", rel, b"hosting data")
    monkeypatch.setattr(test_delta.tempfile, "TemporaryDirectory", forbid_copy)

    assert test_delta.main(delta) == 1
    output = capsys.readouterr().out
    assert "Файл не входит в поставку release/" in output
    assert rel in output


def test_binary_release_file_requires_exact_match(delta, monkeypatch, capsys):
    rel = "filarmonia/static/favicon.png"
    write_file(delta, rel, b"\x89PNG\r\n")
    write_file(delta / "release", rel, b"\x89PNG\n")
    monkeypatch.setattr(test_delta.tempfile, "TemporaryDirectory", forbid_copy)

    assert test_delta.main(delta) == 1
    output = capsys.readouterr().out
    assert "Файл отличается от проекта" in output
    assert rel in output


def test_release_smoke_uses_effective_deployment(delta, monkeypatch):
    rel = "filarmonia/templates/admin/edit.html"
    write_file(delta, rel, b"same template\n")
    write_file(delta / "backup", rel, b"same template\r\n")
    write_file(delta / "backup", ".env", b"env")
    write_file(delta / "backup", "filarmonia.db", b"db")
    write_file(delta / "backup", "filarmonia/static/uploads/user.jpg", b"upload")
    write_file(delta / "backup", "instance/site.db", b"instance")
    write_file(delta / "backup", "ffmpeg-bin/ffmpeg", b"binary")
    write_file(delta / "tmp", "filarmonia.db", b"snapshot")

    def run(args, *, cwd, env):
        assert (cwd / "app.py").read_bytes() == b"new app"
        assert (cwd / rel).read_bytes() == b"same template\r\n"
        assert sorted(p.name for p in cwd.iterdir()) == ["_delta_smoke.py", "app.py", "filarmonia"]
        assert not (cwd / "filarmonia/static/uploads").exists()
        database = Path(env["DATABASE_URL"].removeprefix("sqlite:///"))
        assert database.read_bytes() == b"snapshot"
        assert database.parent == cwd.parent
        assert Path(env["UPLOAD_FOLDER"]) == cwd / "uploads"
        return CompletedProcess(args, 0)

    monkeypatch.setattr(test_delta.subprocess, "run", run)

    assert test_delta.main(delta, release=delta / "release") == 0


def test_builder_copies_new_template_content(tmp_path, monkeypatch):
    rel = "filarmonia/templates/admin/edit.html"
    backup = tmp_path / "backup"
    release = tmp_path / "release"
    for name in ("app.py", "config.py", "requirements.txt", "migrations/versions/0001_example.py"):
        write_file(tmp_path, name, name.encode())
        write_file(backup, name, name.encode())
    write_file(tmp_path, rel, b"new template")
    monkeypatch.setattr(prepare_release, "SRC", str(tmp_path))
    monkeypatch.setattr(prepare_release, "BACKUP", str(backup))
    monkeypatch.setattr(prepare_release, "DST", str(release))

    prepare_release.main()

    assert (release / rel).read_bytes() == b"new template"
