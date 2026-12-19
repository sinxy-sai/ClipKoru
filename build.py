"""Run with the project's build venv on 64-bit Windows."""

import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent


if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("Windows is required to build ClipKoru.exe")
    PyInstaller.__main__.run(
        [
            "--noconfirm",
            "--onedir",
            "--windowed",
            "--noupx",
            "--name",
            "ClipKoru",
            "--icon",
            str(ROOT / "assets" / "ClipKoru-Light.ico"),
            "--add-data",
            f"{ROOT / 'assets'};assets",
            "--add-data",
            f"{ROOT / 'clipkoru' / 'ui'};clipkoru/ui",
            "--collect-data",
            "imageio_ffmpeg",
            "--hidden-import",
            "webview.platforms.edgechromium",
            "--hidden-import",
            "webview.platforms.winforms",
            "--hidden-import",
            "yt_dlp.extractor.twitter",
            "--hidden-import",
            "yt_dlp.extractor.bilibili",
            "--exclude-module",
            "pytest",
            "--exclude-module",
            "playwright",
            "--exclude-module",
            "mutagen",
            "--distpath",
            str(ROOT / "dist"),
            "--specpath",
            str(ROOT / "build"),
            "--workpath",
            str(ROOT / "build"),
            str(ROOT / "main.py"),
        ]
    )
