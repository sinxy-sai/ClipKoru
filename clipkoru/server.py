import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .model import Problem
from .network import describe

PUBLIC = Path(__file__).parent / "ui"
ASSETS = {
    "app.js": "text/javascript; charset=utf-8",
    "style.css": "text/css; charset=utf-8",
    "field.js": "text/javascript; charset=utf-8",
    "icons.js": "text/javascript; charset=utf-8",
    **{
        f"brand/ClipKoru-{mode}{suffix}.svg": "image/svg+xml"
        for mode in ("Light", "Dark")
        for suffix in ("", "-small", "-mark")
    },
}
DIALOG = threading.Lock()


def pick_folder(initial):
    if not DIALOG.acquire(blocking=False):
        raise Problem("请先关闭已打开的文件夹选择窗口。")
    try:
        import tkinter as tk
        from tkinter.filedialog import askdirectory

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            folder = askdirectory(parent=root, title="选择 ClipKoru 保存位置", initialdir=initial)
            return {"directory": str(Path(folder)) if folder else ""}
        finally:
            root.destroy()
    except Exception:
        raise Problem("无法打开文件夹选择窗口，请手动填写路径。") from None
    finally:
        DIALOG.release()


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 32

    def __init__(self, port, service):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = "http://" + self.host
        self.token = secrets.token_urlsafe(32)
        self.service = service


class Handler(BaseHTTPRequestHandler):
    server_version = "ClipKoru"
    sys_version = ""

    def log_message(self, *args):
        pass

    def _valid(self):
        return (
            self.headers.get("Host") == self.server.host
            and self.headers.get("Origin", self.server.url) == self.server.url
            and self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none")
        )

    def _send(self, body, mime, status=200):
        try:
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            cache = "private, max-age=300" if mime == "image/jpeg" else "no-store"
            self.send_header("Cache-Control", cache)
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; "
                "base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionError, TimeoutError):
            pass

    def _json(self, obj, status=200):
        self._send(
            json.dumps(obj, ensure_ascii=False).encode("utf8"),
            "application/json; charset=utf-8",
            status,
        )

    def do_GET(self):
        if not self._valid():
            return self._json({}, 403)
        path = urlsplit(self.path).path
        if path == "/":
            html = (PUBLIC / "index.html").read_text("utf8").replace("__SESSION__", self.server.token)
            html = html.replace("__THEME__", self.server.service.theme())
            return self._send(html.encode("utf8"), "text/html; charset=utf-8")
        if path[1:] in ASSETS:
            return self._send((PUBLIC / path[1:]).read_bytes(), ASSETS[path[1:]])
        if path.startswith("/preview/"):
            try:
                return self._send(self.server.service.preview(path.split("/")[-1]), "image/jpeg")
            except Exception:
                pass
        self._json({}, 404)

    def do_POST(self):
        if not self._valid() or self.headers.get("X-ClipKoru") != self.server.token:
            return self._json({"error": "会话已失效，请刷新页面。"}, 403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 160000 or self.headers.get_content_type() != "application/json":
                return self._json({"error": "无效请求。"}, 400)
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise Problem("无效请求。")
            app = self.server.service
            ident = body.get("id", "")
            match self.path:
                case "/api/state":
                    result = app.state()
                case "/api/inspect":
                    result = app.inspect(body["text"])
                case "/api/add":
                    result = app.enqueue(body["items"])
                case "/api/control":
                    result = app.control(body["action"], ident)
                case "/api/config":
                    result = app.configure(body)
                case "/api/theme":
                    result = app.set_theme(body["theme"])
                case "/api/pick":
                    result = pick_folder(app.state()["settings"]["directory"])
                case "/api/open":
                    result = app.open_folder(ident)
                case "/api/quit" if app.web:
                    result = {}
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                case _:
                    return self._json({}, 404)
            self._json(result)
        except (ValueError, TypeError, KeyError, AttributeError):
            self._json({"error": "参数不正确，请刷新后重试。"}, 400)
        except Exception as exc:
            self._json({"error": describe(exc)}, 400)
