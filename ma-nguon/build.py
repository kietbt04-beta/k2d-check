# -*- coding: utf-8 -*-
"""Unified build script for [K2D CHECK].

Updates BOTH:
  1. ..\\[K2D CHECK]\\[K2D CHECK].exe   (preserves local config.json if present)
  2. ..\\[K2D CHECK]-gui-di.zip         (100% clean archive — NO keys, passwords, config, or user data)

All temporary build artifacts stay strictly inside ma-nguon\\build_temp.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

APP_EXE_BASE = "[K2D CHECK]"
APP_EXE_NAME = f"{APP_EXE_BASE}.exe"
ZIP_NAME = f"{APP_EXE_BASE}-gui-di.zip"


def main() -> int:
    src_dir = Path(__file__).resolve().parent
    root_dir = src_dir.parent

    app_dir = root_dir / APP_EXE_BASE
    zip_path = root_dir / ZIP_NAME
    build_temp = src_dir / "build_temp"
    dist_dir = build_temp / "dist"
    work_dir = build_temp / "work"
    icon_path = src_dir / "assets" / "k2d_check.ico"

    print("=== [1/4] Tao bieu tuong ung dung (.ico) ===")
    subprocess.run(
        [sys.executable, str(src_dir / "assets" / "make_icon.py")],
        cwd=str(src_dir),
        check=True,
    )

    print("=== [2/4] Dong goi file .exe bang PyInstaller ===")
    build_temp.mkdir(parents=True, exist_ok=True)
    pyinstaller_cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        APP_EXE_BASE,
        "--icon",
        str(icon_path),
        "--add-data",
        f"{icon_path};assets",
        "--hidden-import",
        "yt_dlp.extractor.tiktok",
        "--hidden-import",
        "yt_dlp.networking._urllib",
        "--hidden-import",
        "yt_dlp.networking._requests",
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(build_temp),
        str(src_dir / "app.py"),
    ]
    subprocess.run(pyinstaller_cmd, cwd=str(src_dir), check=True)

    built_exe = dist_dir / APP_EXE_NAME
    if not built_exe.exists():
        raise FileNotFoundError(f"Khong tim thay file build: {built_exe}")

    print(f"=== [3/4] Cap nhat thu muc app: {app_dir} ===")
    app_dir.mkdir(parents=True, exist_ok=True)
    target_exe = app_dir / APP_EXE_NAME
    shutil.copy2(built_exe, target_exe)
    print(f"  -> Da cap nhat: {target_exe} ({target_exe.stat().st_size / (1024 * 1024):.2f} MB)")

    print(f"=== [4/4] Tao ban zip sach de gui di: {zip_path} ===")
    if zip_path.exists():
        zip_path.unlink()

    # Zip ONLY the clean executable from build_temp/dist — NEVER copy config.json or user files!
    arc_exe_path = f"{APP_EXE_BASE}/{APP_EXE_NAME}"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.write(built_exe, arcname=arc_exe_path)

    # Verify cleanliness of the zip archive
    with zipfile.ZipFile(zip_path, "r") as zf:
        entries = zf.namelist()
        if entries != [arc_exe_path]:
            raise RuntimeError(f"File zip khong sach, phat hien muc la: {entries}")

    print(f"  -> Da tao ban sach: {zip_path} ({zip_path.stat().st_size / (1024 * 1024):.2f} MB)")
    print("  -> Noi dung zip:", [arc_exe_path])
    print("HOAN TAT BUILD [K2D CHECK]!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
