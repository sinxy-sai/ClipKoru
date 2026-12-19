import threading
from pathlib import Path

import pytest
import requests
from PIL import Image

from clipkoru.model import Problem
from clipkoru.server import LocalServer
from clipkoru.service import Service


def test_theme_storage_is_independent_of_download_settings(tmp_path):
    app = Service(tmp_path)
    try:
        old = app.settings()
        assert app.theme() == "system"
        app.set_theme("dark")
        assert app.state()["theme"] == "dark"
        assert app.settings() == old
        with pytest.raises(Problem):
            app.set_theme("invalid")
    finally:
        app.shutdown()
    reopened = Service(tmp_path)
    try:
        assert reopened.theme() == "dark"
        assert reopened.settings() == old
    finally:
        reopened.shutdown()


def test_app_shell_and_asset_paths(tmp_path):
    app = Service(tmp_path)
    server = LocalServer(0, app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with requests.Session() as client:
            client.trust_env = False
            theme = server.url + "/api/theme"
            assert client.post(theme, json={"theme": "dark"}, timeout=3).status_code == 403
            headers = {"X-ClipKoru": server.token}
            assert (
                client.post(theme, headers=headers, json={"theme": "invalid"}, timeout=3).status_code
                == 400
            )
            assert client.post(theme, headers=headers, json={"theme": "dark"}, timeout=3).ok
            html = client.get(server.url, timeout=3).content.decode("utf-8")
            assert "<title>ClipKoru</title>" in html
            assert 'data-theme="dark"' in html
            assert "__SESSION__" not in html and "__THEME__" not in html
            for name in ["style.css", "field.js", "icons.js", "app.js"]:
                assert client.get(f"{server.url}/{name}", timeout=3).ok
            for mode in ("Light", "Dark"):
                for kind in ("-mark", "-small"):
                    res = client.get(f"{server.url}/brand/ClipKoru-{mode}{kind}.svg", timeout=3)
                    assert res.ok and res.headers["Content-Type"] == "image/svg+xml"
            assert client.get(server.url + "/assets/ClipKoru-Light.ico", timeout=3).status_code == 404
    finally:
        server.shutdown()
        server.server_close()
        app.shutdown()


@pytest.mark.parametrize("mode", ["Light", "Dark"])
def test_windows_icons_have_small_and_large_variants(mode):
    icon = Path(__file__).resolve().parents[1] / "assets" / f"ClipKoru-{mode}.ico"
    with Image.open(icon) as image:
        sizes = image.ico.sizes()
        assert {(16, 16), (32, 32), (256, 256)} <= sizes
