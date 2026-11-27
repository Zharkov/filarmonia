"""Смоук-тест дельта-релиза на временной копии бэкапа хостинга."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


TEXT_EXTENSIONS = {".css", ".html", ".js", ".json", ".mako", ".map", ".md", ".py", ".svg", ".txt", ".xml"}
RUNTIME_DIRS = {"__pycache__", ".pytest_cache", "backups", "instance", "uploads"}
RUNTIME_SUFFIXES = (".pyc", ".db", ".sqlite", ".sqlite3", ".sql", ".sql.gz", "-wal", "-shm", "-journal")


def site_files(folder):
    """Собирает относительные пути файлов приложения и миграций."""
    files = {Path(name) for name in ("app.py", "config.py", "requirements.txt")
             if (folder / name).is_file()}
    for part in ("filarmonia", "migrations"):
        for current, dirs, names in os.walk(folder / part):
            dirs[:] = [name for name in dirs if name not in RUNTIME_DIRS]
            for name in names:
                if name == ".env" or name.startswith(".env.") or name.endswith(RUNTIME_SUFFIXES):
                    continue
                files.add((Path(current) / name).relative_to(folder))
    return files


def comparable_bytes(path):
    """Учитывает разницу переводов строк только в текстовых файлах."""
    data = path.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.suffix.lower() in TEXT_EXTENSIONS else data


def check_release(root, backup, release):
    """Проверяет файлы после наложения дельты, возвращает пути для тестовой сборки."""
    release_files = {path.relative_to(release) for path in release.rglob("*")
                     if path.is_symlink() or path.is_file()}
    if not release_files:
        print("Пустой release/: нет файлов для проверки.")
        return None
    if not backup.is_dir():
        print("Не найден каталог backup/.")
        return None

    source_files = site_files(root)
    deployed_files = site_files(backup) | release_files
    files_to_check = source_files | deployed_files
    deployment = {}
    for rel in sorted(files_to_check):
        path = release / rel if rel in release_files else backup / rel
        if rel in release_files and (rel not in source_files or path.is_symlink()):
            print(f"Файл не входит в поставку release/: {rel.as_posix()}")
        elif rel not in source_files:
            print(f"Лишний файл после наложения release/: {rel.as_posix()}")
        elif (release / rel).is_dir() or rel not in deployed_files:
            print(f"Отсутствует после наложения release/: {rel.as_posix()}")
        elif comparable_bytes(path) != comparable_bytes(root / rel):
            print(f"Файл отличается от проекта: {rel.as_posix()}")
        else:
            deployment[rel] = path
    if len(deployment) != len(files_to_check):
        return None
    return deployment


def check_site():
    from filarmonia import create_app, csrf_cookie, migrate

    app = create_app()
    migrate.upgrade(app)
    client = app.test_client()
    ok = True
    for url in ("/", "/afisha", "/kollektivy", "/admin/login", "/info/ob-uchrezhdenii"):
        code = client.get(url).status_code
        print(url, code)
        ok = ok and code == 200
    print("csrf_cookie:", csrf_cookie.__name__)
    print("ИТОГ:", "OK" if ok else "ЕСТЬ ОШИБКИ")
    return 0 if ok else 1


def main(root=None, *, release=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    release = Path(release) if release is not None else root / "release"
    deployment = check_release(root, root / "backup", release)
    if deployment is None:
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp) / "site"
        for rel, path in deployment.items():
            target = site / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
        database = Path(tmp) / "db.sqlite"
        snapshot = root / "tmp" / "filarmonia.db"
        if snapshot.is_file():
            shutil.copy2(snapshot, database)
        # Отдельный процесс импортирует именно собранный сайт и освобождает SQLite перед уборкой.
        shutil.copy2(__file__, site / "_delta_smoke.py")
        result = subprocess.run(
            [sys.executable, "-c", "from _delta_smoke import check_site; raise SystemExit(check_site())"],
            cwd=site,
            env={**os.environ, "DATABASE_URL": "sqlite:///" + database.as_posix(),
                 "UPLOAD_FOLDER": str(site / "uploads")},
        )
        return result.returncode


if __name__ == "__main__":
    sys.exit(main())
