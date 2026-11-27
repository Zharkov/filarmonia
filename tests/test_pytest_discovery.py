"""Проверка автосбора pytest при запуске из корня проекта."""
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys


def test_default_collection_skips_manual_scripts(tmp_path):
    """Ручные проверки не должны выполняться даже при сборе списка тестов."""
    copyfile(Path(__file__).resolve().parents[1] / "pytest.ini", tmp_path / "pytest.ini")
    for directory, filename in (
        ("tests", "test_example.py"),
        ("scripts", "test_delta.py"),
        ("tmp", "test_align_e2e.py"),
    ):
        folder = tmp_path / directory
        folder.mkdir()
        source = "def test_example(): pass" if directory == "tests" else "raise AssertionError(__file__)"
        (folder / filename).write_text(source, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        cwd=tmp_path,
        env={**os.environ, "PYTEST_ADDOPTS": "", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "tests/test_example.py::test_example" in result.stdout
