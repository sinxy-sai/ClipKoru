from pathlib import Path

import pytest

from clipkoru.paths import default_data_root
from clipkoru.service import Service


def test_new_install(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert default_data_root() == tmp_path / "ClipKoru"
    app = Service(default_data_root())
    try:
        assert Path(app.settings()["directory"]).name == "ClipKoru"
    finally:
        app.shutdown()


@pytest.mark.parametrize(
    ("name", "directory"), [("KiteDL", "纸鸢"), ("Shizhen", "拾帧"), ("Shizhen", "纸鸢")]
)
def test_existing_database_and_directory_are_reused(tmp_path, monkeypatch, name, directory):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    old = tmp_path / name
    downloads = tmp_path / "Downloads" / directory
    downloads.mkdir(parents=True)
    app = Service(old)
    try:
        with app.db:
            app.db.execute(
                "INSERT INTO history VALUES (?,?)", ("old-id", '{"ref":"example","title":"旧记录"}')
            )
    finally:
        app.shutdown()
    assert default_data_root() == old
    upgraded = Service(default_data_root())
    try:
        assert Path(upgraded.settings()["directory"]) == downloads
        assert upgraded.state()["history"][0]["title"] == "旧记录"
        upgraded.configure(dict(directory=str(tmp_path / "custom"), quality="720", audio="m4a"))
    finally:
        upgraded.shutdown()
    reopened = Service(default_data_root())
    try:
        assert Path(reopened.settings()["directory"]) == tmp_path / "custom"
        assert reopened.settings()["audio"] == "m4a"
    finally:
        reopened.shutdown()
    assert not (tmp_path / "ClipKoru").exists()


def test_new_database_has_priority(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    for name in ("Shizhen", "KiteDL", "ClipKoru"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "state.sqlite").touch()
        assert default_data_root() == tmp_path / name
