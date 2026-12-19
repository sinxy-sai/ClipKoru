"""Entry point for ClipKoru Desktop and ClipKoru Web."""

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

from clipkoru.paths import default_data_root
from clipkoru.server import LocalServer
from clipkoru.service import ACTIVE, Service


def desktop(server):
    import webview

    service = server.service
    appearance = service.theme()
    if appearance == "system":
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                appearance = "light" if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] else "dark"
        except OSError:
            appearance = "light"
    icon = Path(__file__).resolve().parent / "assets" / f"ClipKoru-{appearance.title()}.ico"
    window = webview.create_window(
        "ClipKoru",
        server.url,
        width=1200,
        height=850,
        min_size=(850, 620),
        background_color="#111821" if appearance == "dark" else "#f5f8f7",
        text_select=True,
    )

    def before_close():
        with service.lock:
            pending = any(job.status in ACTIVE for job in service.jobs.values())
        if pending:
            return window.create_confirmation_dialog(
                "退出 ClipKoru", "退出将取消正在下载的任务，确定退出吗？"
            )

    window.events.closing += before_close
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        webview.start(
            gui="edgechromium",
            private_mode=True,
            icon=str(icon),
            localization={"global.quitConfirmation": "要退出 ClipKoru 吗？"},
        )
    finally:
        server.shutdown()
        worker.join()


def main():
    parser = argparse.ArgumentParser(description="ClipKoru · 本地媒体下载工具")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--web", action="store_true", help="使用默认浏览器打开网页")
    group.add_argument("--headless", action="store_true", help="只启动本地服务")
    parser.add_argument("--port", type=int, default=None, help="本机端口，0 表示自动分配")
    parser.add_argument("--data-dir", type=Path, help="配置与历史记录目录")
    args = parser.parse_args()
    web_mode = args.web or args.headless or sys.platform != "win32"
    port = args.port if args.port is not None else (17366 if web_mode else 0)
    service = Service(args.data_dir or default_data_root(), web_mode)
    try:
        try:
            server = LocalServer(port, service)
        except OSError:
            if args.port is not None or args.headless:
                raise
            server = LocalServer(0, service)
        with server:
            if sys.stdout:
                print(server.url, flush=True)
            if web_mode:
                if not args.headless:
                    webbrowser.open(server.url)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
            else:
                desktop(server)
    finally:
        service.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if sys.stderr is not None or sys.platform != "win32":
            raise
        import ctypes

        ctypes.windll.user32.MessageBoxW(
            0, f"启动失败，请检查 WebView2 或尝试 Web 模式。\n{exc}", "ClipKoru", 16
        )
