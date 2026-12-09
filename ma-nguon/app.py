# -*- coding: utf-8 -*-
"""Application entry point for [K2D CHECK]."""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

from k2d_check.ui.main_window import MainWindow


def _resolve_icon_path() -> Path | None:
    candidates = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS) / "assets" / "k2d_check.ico")
    base = Path(__file__).resolve().parent
    candidates.append(base / "assets" / "k2d_check.ico")
    for p in candidates:
        if p.exists():
            return p
    return None


def main() -> int:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName("[K2D CHECK]")

    window = MainWindow(icon_path=_resolve_icon_path())
    window.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
