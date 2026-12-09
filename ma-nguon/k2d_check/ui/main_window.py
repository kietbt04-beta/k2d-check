# -*- coding: utf-8 -*-
"""Main application window and background worker for [K2D CHECK]."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, List, Optional

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_VERSION
from ..config import load_settings, save_settings
from ..models import AppSettings, ChannelCheckResult, PasskeyResult
from ..tiktok_client import TikTokClient
from ..utils import parse_input_lines
from .theme import STYLESHEET
from .widgets import (
    ChannelResultCard,
    PasskeyResultCard,
    SegmentedTabBar,
    SettingsDialog,
)

TAB_META = {
    "shadowban": {
        "title": "Check Shadowban",
        "subtitle": "Kiểm tra kênh hoặc video TikTok có bị hạn chế đề xuất, shadowban, kèm GEO và thiết bị đăng.",
        "placeholder": "Dán username, link profile hoặc link video TikTok (mỗi dòng 1 mục)...\nVí dụ:\ncar_luxury47\nhttps://www.tiktok.com/@car_luxury47",
        "helper": "Hỗ trợ @username, link profile hoặc link video. Mỗi dòng 1 mục.",
    },
    "passkey": {
        "title": "Check Passkey",
        "subtitle": "Xem tài khoản TikTok có Passkey / email / SĐT / OAuth (Google, Facebook...) / mật khẩu hay không.",
        "placeholder": "Dán username hoặc link profile TikTok (mỗi dòng 1 tài khoản)...\nVí dụ:\ntvmy04\nc2vtool",
        "helper": "Mỗi dòng 1 username hoặc link profile TikTok.",
    },
    "duplicate": {
        "title": "Check Video trùng",
        "subtitle": "Dán link video hoặc username kênh — lấy video mới nhất, báo bản gốc / trùng, kèm shadowban, GEO và thiết bị đăng.",
        "placeholder": "Dán username kênh hoặc link video TikTok (mỗi dòng 1 mục)...\nVí dụ:\ncar_luxury47\nhttps://www.tiktok.com/@car_luxury47/video/...",
        "helper": "Hỗ trợ link video hoặc username kênh (quét các video gần nhất).",
    },
}


class CheckWorker(QThread):
    """Background thread executing TikTok checks without freezing the GUI."""

    progress = pyqtSignal(int, int, str)
    result_ready = pyqtSignal(str, object)
    finished_all = pyqtSignal(int, int)

    def __init__(
        self,
        mode: str,
        targets: List[str],
        settings: AppSettings,
        videos_limit: int,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.mode = mode
        self.targets = targets
        self.settings = settings
        self.videos_limit = videos_limit
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        client = TikTokClient(self.settings)
        total = len(self.targets)
        done = 0
        try:
            for idx, item in enumerate(self.targets, start=1):
                if self._cancelled:
                    break
                self.progress.emit(done, total, f"Đang kiểm tra {idx}/{total}: {item}")
                if self.mode == "passkey":
                    res = client.check_passkey(item)
                else:
                    res = client.check_channel_or_video(
                        item,
                        mode=self.mode,
                        videos_limit=self.videos_limit,
                        progress_cb=lambda msg, d=done, t=total: self.progress.emit(d, t, msg),
                    )
                done += 1
                self.result_ready.emit(self.mode, res)
                self.progress.emit(done, total, f"Hoàn tất {done}/{total}")
        finally:
            client.close()
            self.finished_all.emit(done, total)


class MainWindow(QMainWindow):
    """Main dark-navy desktop window for [K2D CHECK]."""

    def __init__(self, icon_path: Optional[Path] = None) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — TikTok Shadowban • Passkey • Video Trùng")
        self.setMinimumSize(640, 740)
        self.resize(740, 860)
        self.setStyleSheet(STYLESHEET)

        if icon_path and icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.settings = load_settings()
        self._worker: Optional[CheckWorker] = None
        self._results_by_tab: dict[str, List[Any]] = {
            "shadowban": [],
            "passkey": [],
            "duplicate": [],
        }
        self._inputs_by_tab: dict[str, str] = {
            "shadowban": "",
            "passkey": "",
            "duplicate": "",
        }
        self._current_tab = "passkey"

        self._build_ui()
        self._apply_tab_ui("passkey")

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(20, 14, 20, 16)
        root_layout.setSpacing(12)

        # Top brand & utility bar
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        brand = QLabel(APP_NAME)
        brand.setObjectName("BrandBadge")
        top_bar.addWidget(brand)

        ver = QLabel(f"v{APP_VERSION}")
        ver.setObjectName("VersionTag")
        top_bar.addWidget(ver)
        top_bar.addStretch(1)

        self.btn_export = QPushButton("Xuất kết quả")
        self.btn_export.setObjectName("TopToolBtn")
        self.btn_export.setCursor(Qt.PointingHandCursor)
        self.btn_export.clicked.connect(self._on_export)
        top_bar.addWidget(self.btn_export)

        self.btn_clear = QPushButton("Xóa kết quả")
        self.btn_clear.setObjectName("TopToolBtn")
        self.btn_clear.setCursor(Qt.PointingHandCursor)
        self.btn_clear.clicked.connect(self._on_clear_results)
        top_bar.addWidget(self.btn_clear)

        self.btn_settings = QPushButton("⚙ Cài đặt")
        self.btn_settings.setObjectName("TopToolBtn")
        self.btn_settings.setCursor(Qt.PointingHandCursor)
        self.btn_settings.clicked.connect(self._on_open_settings)
        top_bar.addWidget(self.btn_settings)

        root_layout.addLayout(top_bar)

        # Main Card Container
        main_card = QFrame()
        main_card.setObjectName("MainCard")
        card_layout = QVBoxLayout(main_card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(14)

        # Segmented 3-Tab Switcher
        self.tab_bar = SegmentedTabBar(initial_tab="passkey")
        self.tab_bar.tab_changed.connect(self._on_tab_changed)
        card_layout.addWidget(self.tab_bar)

        # Title & Subtitle
        self.lbl_title = QLabel()
        self.lbl_title.setObjectName("TabTitle")
        self.lbl_title.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(self.lbl_title)

        self.lbl_subtitle = QLabel()
        self.lbl_subtitle.setObjectName("TabSubtitle")
        self.lbl_subtitle.setAlignment(Qt.AlignCenter)
        self.lbl_subtitle.setWordWrap(True)
        card_layout.addWidget(self.lbl_subtitle)

        # Target Input Area
        self.txt_input = QPlainTextEdit()
        self.txt_input.setObjectName("TargetInput")
        self.txt_input.setFixedHeight(108)
        card_layout.addWidget(self.txt_input)

        # Helper & video count row
        helper_row = QHBoxLayout()
        helper_row.setContentsMargins(2, 0, 2, 0)
        self.lbl_helper = QLabel()
        self.lbl_helper.setObjectName("HelperLabel")
        helper_row.addWidget(self.lbl_helper)
        helper_row.addStretch(1)

        self.video_limit_wrap = QWidget()
        vl_layout = QHBoxLayout(self.video_limit_wrap)
        vl_layout.setContentsMargins(0, 0, 0, 0)
        vl_layout.setSpacing(6)
        vl_lbl = QLabel("Video/kênh:")
        vl_lbl.setObjectName("HelperLabel")
        vl_layout.addWidget(vl_lbl)
        self.spin_video_limit = QSpinBox()
        self.spin_video_limit.setRange(1, 20)
        self.spin_video_limit.setValue(self.settings.videos_per_channel)
        self.spin_video_limit.setFixedWidth(64)
        vl_layout.addWidget(self.spin_video_limit)
        helper_row.addWidget(self.video_limit_wrap)
        card_layout.addLayout(helper_row)

        # Action buttons row (Big White "Kiểm tra" + optional "Dừng")
        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        self.btn_check = QPushButton("Kiểm tra")
        self.btn_check.setObjectName("PrimaryButton")
        self.btn_check.setCursor(Qt.PointingHandCursor)
        self.btn_check.setMinimumHeight(46)
        self.btn_check.clicked.connect(self._on_start_check)
        action_row.addWidget(self.btn_check, 1)

        self.btn_stop = QPushButton("Dừng")
        self.btn_stop.setObjectName("StopButton")
        self.btn_stop.setCursor(Qt.PointingHandCursor)
        self.btn_stop.setMinimumHeight(46)
        self.btn_stop.setVisible(False)
        self.btn_stop.clicked.connect(self._on_stop_check)
        action_row.addWidget(self.btn_stop)
        card_layout.addLayout(action_row)

        # Progress row
        self.lbl_progress = QLabel("Sẵn sàng kiểm tra")
        self.lbl_progress.setObjectName("ProgressLabel")
        self.lbl_progress.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(self.lbl_progress)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("ThinProgress")
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        card_layout.addWidget(self.progress_bar)

        # Scrollable Results Container
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.results_container = QWidget()
        self.results_container.setObjectName("ResultsContainer")
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setContentsMargins(0, 2, 4, 4)
        self.results_layout.setSpacing(12)
        self.results_layout.addStretch(1)

        self.scroll_area.setWidget(self.results_container)
        card_layout.addWidget(self.scroll_area, 1)

        root_layout.addWidget(main_card, 1)

    # ------------------------------------------------------------------
    # Tab & Result Rendering
    # ------------------------------------------------------------------
    def _on_tab_changed(self, new_tab: str) -> None:
        self._inputs_by_tab[self._current_tab] = self.txt_input.toPlainText()
        self._current_tab = new_tab
        self._apply_tab_ui(new_tab)

    def _apply_tab_ui(self, tab_key: str) -> None:
        meta = TAB_META[tab_key]
        self.lbl_title.setText(meta["title"])
        self.lbl_subtitle.setText(meta["subtitle"])
        self.txt_input.setPlaceholderText(meta["placeholder"])
        self.txt_input.setPlainText(self._inputs_by_tab.get(tab_key, ""))
        self.lbl_helper.setText(meta["helper"])
        self.video_limit_wrap.setVisible(tab_key in ("shadowban", "duplicate"))
        self._render_results_for_tab(tab_key)

    def _clear_results_widgets(self) -> None:
        while self.results_layout.count():
            item = self.results_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _render_results_for_tab(self, tab_key: str) -> None:
        self._clear_results_widgets()
        items = self._results_by_tab.get(tab_key, [])
        if not items:
            empty = QLabel("Chưa có kết quả. Dán username hoặc link TikTok ở trên rồi bấm \"Kiểm tra\".")
            empty.setObjectName("EmptyHint")
            empty.setAlignment(Qt.AlignCenter)
            empty.setWordWrap(True)
            self.results_layout.addWidget(empty)
            self.results_layout.addStretch(1)
            return

        for res in items:
            self._append_result_card(tab_key, res, insert_stretch=False)
        self.results_layout.addStretch(1)

    def _append_result_card(
        self, tab_key: str, result: Any, insert_stretch: bool = True
    ) -> None:
        if tab_key != self._current_tab:
            return
        # Remove empty hint if present
        if self.results_layout.count() >= 1:
            first_w = self.results_layout.itemAt(0).widget()
            if isinstance(first_w, QLabel) and first_w.objectName() == "EmptyHint":
                self._clear_results_widgets()

        if isinstance(result, PasskeyResult):
            card: QWidget = PasskeyResultCard(result)
        elif isinstance(result, ChannelCheckResult):
            card = ChannelResultCard(result, mode=tab_key)
        else:
            return

        if insert_stretch:
            # Insert before the trailing stretch
            count = self.results_layout.count()
            if count > 0 and self.results_layout.itemAt(count - 1).spacerItem() is not None:
                self.results_layout.insertWidget(count - 1, card)
            else:
                self.results_layout.addWidget(card)
                self.results_layout.addStretch(1)
        else:
            self.results_layout.addWidget(card)

    # ------------------------------------------------------------------
    # Actions: Start, Stop, Clear, Settings, Export
    # ------------------------------------------------------------------
    def _on_start_check(self) -> None:
        if self._worker and self._worker.isRunning():
            return

        raw_text = self.txt_input.toPlainText()
        targets = parse_input_lines(raw_text)
        if not targets:
            QMessageBox.information(
                self,
                APP_NAME,
                "Vui lòng nhập ít nhất 1 username hoặc link TikTok trước khi bấm Kiểm tra.",
            )
            return

        tab_key = self._current_tab
        self._inputs_by_tab[tab_key] = raw_text
        self._results_by_tab[tab_key] = []
        self._clear_results_widgets()
        self.results_layout.addStretch(1)

        self.btn_check.setEnabled(False)
        self.btn_check.setText("Đang kiểm tra...")
        self.btn_stop.setVisible(True)
        self.tab_bar.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(targets))
        self.progress_bar.setValue(0)
        self.lbl_progress.setText(f"Bắt đầu kiểm tra 0/{len(targets)}...")

        self._worker = CheckWorker(
            mode=tab_key,
            targets=targets,
            settings=self.settings,
            videos_limit=self.spin_video_limit.value(),
            parent=self,
        )
        self._worker.progress.connect(self._on_worker_progress)
        self._worker.result_ready.connect(self._on_worker_result)
        self._worker.finished_all.connect(self._on_worker_finished)
        self._worker.start()

    def _on_stop_check(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self.lbl_progress.setText("Đang dừng kiểm tra...")
            self.btn_stop.setEnabled(False)

    def _on_worker_progress(self, done: int, total: int, message: str) -> None:
        self.progress_bar.setRange(0, max(1, total))
        self.progress_bar.setValue(done)
        self.lbl_progress.setText(message)

    def _on_worker_result(self, mode: str, result: Any) -> None:
        self._results_by_tab.setdefault(mode, []).append(result)
        self._append_result_card(mode, result, insert_stretch=True)

    def _on_worker_finished(self, done: int, total: int) -> None:
        self.btn_check.setEnabled(True)
        self.btn_check.setText("Kiểm tra")
        self.btn_stop.setVisible(False)
        self.btn_stop.setEnabled(True)
        self.tab_bar.setEnabled(True)
        self.progress_bar.setValue(done)
        self.lbl_progress.setText(f"Hoàn tất {done}/{total}")
        self._worker = None

    def _on_clear_results(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self._results_by_tab[self._current_tab] = []
        self._render_results_for_tab(self._current_tab)
        self.lbl_progress.setText("Sẵn sàng kiểm tra")
        self.progress_bar.setVisible(False)
        self.progress_bar.setValue(0)

    def _on_open_settings(self) -> None:
        dlg = SettingsDialog(self.settings, parent=self)
        if dlg.exec_() == SettingsDialog.Accepted:
            self.settings = dlg.get_settings()
            self.spin_video_limit.setValue(self.settings.videos_per_channel)
            save_settings(self.settings)

    def _on_export(self) -> None:
        items = self._results_by_tab.get(self._current_tab, [])
        if not items:
            QMessageBox.information(self, APP_NAME, "Chưa có kết quả ở tab hiện tại để xuất.")
            return

        default_name = f"K2D_CHECK_{self._current_tab}.txt"
        path_str, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Xuất kết quả kiểm tra",
            default_name,
            "Text File (*.txt);;CSV File (*.csv)",
        )
        if not path_str:
            return

        out_path = Path(path_str)
        try:
            if out_path.suffix.lower() == ".csv" or "CSV" in selected_filter:
                self._export_csv(out_path, self._current_tab, items)
            else:
                self._export_txt(out_path, self._current_tab, items)
            QMessageBox.information(self, APP_NAME, f"Đã xuất kết quả ra:\n{out_path}")
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, f"Không thể xuất file: {exc}")

    @staticmethod
    def _export_txt(path: Path, tab_key: str, items: List[Any]) -> None:
        blocks = []
        for it in items:
            if isinstance(it, PasskeyResult):
                blocks.append(it.format_text())
            elif isinstance(it, ChannelCheckResult):
                blocks.append(it.format_text(mode=tab_key))
        path.write_text("\n\n" + ("\n\n" + "=" * 48 + "\n\n").join(blocks) + "\n", encoding="utf-8")

    @staticmethod
    def _export_csv(path: Path, tab_key: str, items: List[Any]) -> None:
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            if tab_key == "passkey":
                writer.writerow(["Username", "Tồn tại", "Passkey", "Email", "SĐT", "OAuth", "Mật khẩu", "Ghi chú"])
                for it in items:
                    if isinstance(it, PasskeyResult):
                        writer.writerow(
                            [
                                it.username or it.query,
                                it.account_exists,
                                it.has_passkey,
                                it.has_email,
                                it.has_phone,
                                ", ".join(it.oauth_platforms) if it.oauth_platforms else it.has_oauth,
                                it.has_password,
                                it.note,
                            ]
                        )
            else:
                writer.writerow(
                    ["Kênh", "Video #", "Video ID", "Tiêu đề", "Trùng", "Shadowban", "GEO", "Thiết bị", "View", "Tim", "Bình luận", "Link video", "Link bản gốc"]
                )
                for it in items:
                    if isinstance(it, ChannelCheckResult):
                        for v in it.videos:
                            writer.writerow(
                                [
                                    it.username or it.query,
                                    v.index,
                                    v.video_id,
                                    v.title,
                                    v.duplicate_status,
                                    v.shadowban_status,
                                    v.geo,
                                    v.device,
                                    v.play_count,
                                    v.like_count,
                                    v.comment_count,
                                    v.video_url,
                                    v.original_video_url,
                                ]
                            )

    def closeEvent(self, event) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(1500)
        super().closeEvent(event)
