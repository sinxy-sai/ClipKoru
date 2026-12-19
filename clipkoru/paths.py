"""Resolve native storage while keeping earlier installations in place."""

import os
from pathlib import Path

APP = "ClipKoru"
PREVIOUS_NAMES = ("KiteDL", "Shizhen")


def default_data_root() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    for name in (APP, *PREVIOUS_NAMES):
        if (base / name / "state.sqlite").is_file():
            return base / name
    return base / APP


def default_downloads(root: Path) -> Path:
    downloads = Path.home() / "Downloads"
    if root.name in PREVIOUS_NAMES:
        # KiteDL used the earlier name when that folder already existed.
        legacy = ("拾帧", "纸鸢") if root.name == "Shizhen" else ("纸鸢",)
        for name in legacy:
            if (downloads / name).is_dir():
                return downloads / name
    return downloads / APP
