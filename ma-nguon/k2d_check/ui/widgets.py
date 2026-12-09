# -*- coding: utf-8 -*-
"""Custom dark-theme PyQt5 widgets for [K2D CHECK]."""

from __future__ import annotations

import html
from typing import Optional

from PyQt5.QtCore import Qt, QUrl, pyqtSignal
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..models import AppSettings, ChannelCheckResult, PasskeyResult, VideoCheckResult
from ..utils import COUNTRY_NAMES, format_count
from .theme import COLORS


def _badge_html(text: str, color: str, bg: str, symbol: str = "") -> str:
    sym_html = (
        f"&nbsp;<span style='background-color:{bg}; color:{color}; "
        f"font-weight:700;'>&nbsp;{symbol}&nbsp;</span>"
        if symbol
        else ""
    )
    return f"<span style='color:{color}; font-weight:700;'>{html.escape(text)}</span>{sym_html}"


def _tree_line(branch: str, label: str, value_html: str) -> QLabel:
    lbl = QLabel()
    lbl.setTextFormat(Qt.RichText)
    lbl.setWordWrap(True)
    lbl.setOpenExternalLinks(True)
    lbl.setTextInteractionFlags(Qt.TextBrowserInteraction | Qt.TextSelectableByMouse)
    lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
    lbl.setMinimumHeight(24)
    lbl.setContentsMargins(0, 1, 0, 1)
    lbl.setText(
        f"<div style='line-height:145%;'>"
        f"<span style='font-family:Consolas,monospace; color:{COLORS['tree_branch']}; font-size:13px;'>{branch}</span>"
        f"&nbsp;&nbsp;<span style='color:{COLORS['text_secondary']}; font-size:13px;'>{html.escape(label)}:</span> "
        f"<span style='font-size:13px;'>{value_html}</span>"
        f"</div>"
    )
    return lbl


class SegmentedTabBar(QFrame):
    """Three-tab pill switcher: Shadowban | Passkey | Video trùng."""

    tab_changed = pyqtSignal(str)

    TABS = (
        ("shadowban", "Shadowban"),
        ("passkey", "Passkey"),
        ("duplicate", "Video trùng"),
    )

    def __init__(self, initial_tab: str = "passkey", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("SegmentedBar")
        self._buttons: dict[str, QPushButton] = {}
        self._current = initial_tab

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        for key, label in self.TABS:
            btn = QPushButton(label)
            btn.setObjectName("SegTab")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self.set_current_tab(k))
            layout.addWidget(btn, 1)
            self._buttons[key] = btn

        self.set_current_tab(initial_tab, emit=False)

    @property
    def current_tab(self) -> str:
        return self._current

    def set_current_tab(self, key: str, emit: bool = True) -> None:
        if key not in self._buttons:
            return
        self._current = key
        for k, btn in self._buttons.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if emit:
            self.tab_changed.emit(key)


class PasskeyResultCard(QFrame):
    """Tree-structured Passkey result card matching reference screenshots 1 & 2."""

    def __init__(self, result: PasskeyResult, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("ResultCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self._result = result

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 14)
        outer.setSpacing(10)

        # Header row: @username + Copy button
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        handle_text = f"@{result.username}" if result.username else result.query
        handle_lbl = QLabel()
        handle_lbl.setObjectName("CardHandle")
        if result.username:
            handle_lbl.setTextFormat(Qt.RichText)
            handle_lbl.setOpenExternalLinks(True)
            handle_lbl.setText(
                f"<a href='https://www.tiktok.com/@{html.escape(result.username)}' "
                f"style='color:{COLORS['text_primary']}; text-decoration:none;'>"
                f"{html.escape(handle_text)}</a>"
            )
        else:
            handle_lbl.setText(handle_text)
        header.addWidget(handle_lbl)

        sub_parts = []
        if result.nickname and result.nickname.lower() != (result.username or "").lower():
            sub_parts.append(result.nickname)
        if result.follower_count is not None:
            sub_parts.append(f"{format_count(result.follower_count)} follower")
        if sub_parts:
            sub_lbl = QLabel(" · ".join(sub_parts))
            sub_lbl.setObjectName("SummaryLabel")
            header.addWidget(sub_lbl)

        header.addStretch(1)

        if result.account_exists is True:
            ex_lbl = QLabel("Tồn tại")
            ex_lbl.setStyleSheet(
                f"background-color:{COLORS['green_bg']}; color:{COLORS['green']}; "
                "border-radius:6px; padding:2px 8px; font-size:11px; font-weight:600;"
            )
            header.addWidget(ex_lbl)
        elif result.account_exists is False:
            ex_lbl = QLabel("Không tồn tại")
            ex_lbl.setStyleSheet(
                f"background-color:{COLORS['red_bg']}; color:{COLORS['red']}; "
                "border-radius:6px; padding:2px 8px; font-size:11px; font-weight:600;"
            )
            header.addWidget(ex_lbl)

        copy_btn = QPushButton("Sao chép")
        copy_btn.setObjectName("CopySmallBtn")
        copy_btn.setCursor(Qt.PointingHandCursor)
        copy_btn.clicked.connect(self._copy_text)
        header.addWidget(copy_btn)
        outer.addLayout(header)

        # Divider
        div = QFrame()
        div.setObjectName("Divider")
        outer.addWidget(div)

        # Tree container
        if result.status in ("not_found", "error") and result.has_passkey is None and result.has_email is None:
            banner = QFrame()
            banner.setObjectName("ErrorBanner")
            bl = QVBoxLayout(banner)
            bl.setContentsMargins(10, 8, 10, 8)
            msg = QLabel(result.note or "Không thể kiểm tra tài khoản này.")
            msg.setWordWrap(True)
            msg.setStyleSheet("color:#FCA5A5; font-size:12.5px;")
            bl.addWidget(msg)
            outer.addWidget(banner)
            return

        tree_box = QFrame()
        tree_box.setObjectName("TreeBox")
        tb = QVBoxLayout(tree_box)
        tb.setContentsMargins(12, 10, 12, 10)
        tb.setSpacing(6)

        def bool_badge(val: Optional[bool], extra: str = "") -> str:
            suffix = f" <span style='color:{COLORS['text_muted']};'>({html.escape(extra)})</span>" if extra else ""
            if val is True:
                return _badge_html("CÓ", COLORS["green"], COLORS["green_bg"], "✓") + suffix
            if val is False:
                return _badge_html("KHÔNG", COLORS["red"], COLORS["red_bg"], "✕")
            return _badge_html("CHƯA RÕ", COLORS["amber"], COLORS["amber_bg"], "!")

        if result.oauth_platforms:
            oauth_html = (
                f"<span style='color:{COLORS['cyan']}; font-weight:700;'>"
                f"{html.escape(', '.join(result.oauth_platforms))}</span>"
            )
        else:
            oauth_html = bool_badge(result.has_oauth)

        tb.addWidget(_tree_line("├", "Passkey", bool_badge(result.has_passkey)))
        tb.addWidget(_tree_line("├", "Email", bool_badge(result.has_email, result.masked_email)))
        tb.addWidget(_tree_line("├", "SĐT", bool_badge(result.has_phone, result.masked_phone)))
        tb.addWidget(_tree_line("├", "OAuth", oauth_html))
        tb.addWidget(_tree_line("└", "Mật khẩu", bool_badge(result.has_password)))
        outer.addWidget(tree_box)

        if result.note:
            note_frame = QFrame()
            note_frame.setObjectName("NoteBanner")
            nl = QVBoxLayout(note_frame)
            nl.setContentsMargins(10, 8, 10, 8)
            n_lbl = QLabel(result.note)
            n_lbl.setWordWrap(True)
            n_lbl.setStyleSheet("color:#FCD34D; font-size:12px;")
            nl.addWidget(n_lbl)
            outer.addWidget(note_frame)

    def _copy_text(self) -> None:
        QApplication.clipboard().setText(self._result.format_text())


class ChannelResultCard(QFrame):
    """Channel/Video result card matching reference screenshot 3."""

    def __init__(
        self,
        result: ChannelCheckResult,
        mode: str = "duplicate",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("ResultCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self._result = result
        self._mode = mode

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 14)
        outer.setSpacing(10)

        # Header row: @username + summary counts + copy
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)

        handle_text = f"@{result.username}" if result.username else result.query
        handle_lbl = QLabel()
        handle_lbl.setObjectName("CardHandle")
        if result.username:
            handle_lbl.setTextFormat(Qt.RichText)
            handle_lbl.setOpenExternalLinks(True)
            handle_lbl.setText(
                f"<a href='https://www.tiktok.com/@{html.escape(result.username)}' "
                f"style='color:{COLORS['text_primary']}; text-decoration:none;'>"
                f"{html.escape(handle_text)}</a>"
            )
        else:
            handle_lbl.setText(handle_text)
        header.addWidget(handle_lbl)

        sub_parts = []
        if result.nickname and result.nickname.lower() != (result.username or "").lower():
            sub_parts.append(result.nickname)
        if result.follower_count is not None:
            sub_parts.append(f"{format_count(result.follower_count)} follower")
        if sub_parts:
            sub_lbl = QLabel(" · ".join(sub_parts))
            sub_lbl.setObjectName("SummaryLabel")
            header.addWidget(sub_lbl)

        header.addStretch(1)

        if result.videos:
            summary = QLabel(result.summary_text())
            summary.setObjectName("SummaryLabel")
            header.addWidget(summary)

        copy_btn = QPushButton("Sao chép")
        copy_btn.setObjectName("CopySmallBtn")
        copy_btn.setCursor(Qt.PointingHandCursor)
        copy_btn.clicked.connect(self._copy_text)
        header.addWidget(copy_btn)
        outer.addLayout(header)

        div = QFrame()
        div.setObjectName("Divider")
        outer.addWidget(div)

        if result.status != "ok" and not result.videos:
            banner = QFrame()
            banner.setObjectName("ErrorBanner" if result.status in ("error", "not_found") else "NoteBanner")
            bl = QVBoxLayout(banner)
            bl.setContentsMargins(10, 8, 10, 8)
            msg = QLabel(result.error_message or result.account_note or "Không thể lấy dữ liệu.")
            msg.setWordWrap(True)
            msg.setStyleSheet(
                "color:#FCA5A5; font-size:12.5px;"
                if result.status in ("error", "not_found")
                else "color:#FCD34D; font-size:12.5px;"
            )
            bl.addWidget(msg)
            outer.addWidget(banner)
            return

        # Account shadowban overview line (especially helpful on Shadowban tab)
        if mode == "shadowban" and result.account_note:
            acc_frame = QFrame()
            acc_frame.setObjectName("TreeBox")
            al = QHBoxLayout(acc_frame)
            al.setContentsMargins(10, 7, 10, 7)
            status_color = {
                "no": COLORS["green"],
                "yes": COLORS["red"],
                "suspect": COLORS["amber"],
                "private": COLORS["amber"],
                "banned": COLORS["red"],
            }.get(result.account_shadowban, COLORS["text_secondary"])
            acc_lbl = QLabel(result.account_note)
            acc_lbl.setWordWrap(True)
            acc_lbl.setStyleSheet(f"color:{status_color}; font-size:12.5px; font-weight:600;")
            al.addWidget(acc_lbl)
            outer.addWidget(acc_frame)

        # Render each video item cleanly
        for i, video in enumerate(result.videos):
            if i > 0:
                vdiv = QFrame()
                vdiv.setObjectName("Divider")
                outer.addWidget(vdiv)
            outer.addWidget(self._build_video_widget(video))

    def _build_video_widget(self, v: VideoCheckResult) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(2, 4, 2, 4)
        layout.setSpacing(5)

        # Title row (clickable link to TikTok video)
        short_title = v.title.strip()
        if len(short_title) > 130:
            short_title = short_title[:127] + "..."
        title_lbl = QLabel()
        title_lbl.setWordWrap(True)
        title_lbl.setTextFormat(Qt.RichText)
        title_lbl.setOpenExternalLinks(True)
        title_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        title_lbl.setMinimumHeight(24)
        title_lbl.setText(
            f"<div style='line-height:140%;'>"
            f"<span style='color:#94A3B8;'>🎬</span> "
            f"<a href='{html.escape(v.video_url)}' "
            f"style='color:{COLORS['text_primary']}; font-weight:700; font-size:13.5px; text-decoration:none;'>"
            f"Video {v.index} — {html.escape(short_title)}</a>"
            f"</div>"
        )
        layout.addWidget(title_lbl)

        # Tree lines
        rows: list[tuple[str, str]] = []

        # Trùng row
        if v.duplicate_status == "duplicate":
            dup_html = _badge_html("TRÙNG", COLORS["amber"], COLORS["amber_bg"], "▲")
            if v.duplicate_reason:
                dup_html += f" <span style='color:{COLORS['text_muted']}; font-size:11.5px;'>({html.escape(v.duplicate_reason)})</span>"
        elif v.duplicate_status == "original":
            dup_html = _badge_html("BẢN GỐC", COLORS["green"], COLORS["green_bg"], "✓")
        else:
            dup_html = _badge_html("CHƯA RÕ", COLORS["text_secondary"], "#1E293B", "?")

        if self._mode == "duplicate":
            rows.append(("Trùng", dup_html))

        # Shadowban row
        if v.shadowban_status == "no":
            sb_html = _badge_html("KHÔNG", COLORS["green"], COLORS["green_bg"], "✓")
        elif v.shadowban_status == "yes":
            sb_html = _badge_html("CÓ", COLORS["red"], COLORS["red_bg"], "✕")
            if v.shadowban_reason:
                sb_html += f" <span style='color:#FCA5A5; font-size:11.5px;'>({html.escape(v.shadowban_reason)})</span>"
        elif v.shadowban_status == "suspect":
            sb_html = _badge_html("NGHI NGỜ", COLORS["amber"], COLORS["amber_bg"], "▲")
            if v.shadowban_reason:
                sb_html += f" <span style='color:#FCD34D; font-size:11.5px;'>({html.escape(v.shadowban_reason)})</span>"
        elif v.shadowban_status == "private":
            sb_html = _badge_html("RIÊNG TƯ", COLORS["amber"], COLORS["amber_bg"], "🔒")
        else:
            sb_html = _badge_html("CHƯA RÕ", COLORS["text_secondary"], "#1E293B", "?")
        rows.append(("Shadowban", sb_html))

        if self._mode == "shadowban":
            rows.append(("Trùng", dup_html))

        # GEO row
        geo_code = (v.geo or "").upper()
        if geo_code:
            geo_name = COUNTRY_NAMES.get(geo_code, "")
            geo_tip = f" <span style='color:{COLORS['text_muted']}; font-size:11.5px;'>({html.escape(geo_name)})</span>" if geo_name else ""
            geo_html = (
                f"<span style='background-color:#1E293B; color:#E2E8F0; padding:1px 6px; "
                f"border-radius:4px; font-weight:700;'>{html.escape(geo_code)}</span>{geo_tip}"
            )
        else:
            geo_html = f"<span style='color:{COLORS['text_muted']};'>Không rõ</span>"
        rows.append(("GEO", geo_html))

        # Thiết bị row
        dev_html = f"<span style='color:{COLORS['text_primary']}; font-weight:500;'>{html.escape(v.device or 'Không rõ')}</span>"
        rows.append(("Thiết bị", dev_html))

        # Original link row (when duplicate)
        if v.duplicate_status == "duplicate" and v.original_video_url:
            orig_html = (
                f"<a href='{html.escape(v.original_video_url)}' "
                f"style='color:{COLORS['cyan']}; text-decoration:underline; font-weight:600;'>"
                f"Xem bản gốc</a>"
            )
            rows.append(("Gốc", orig_html))

        for idx, (label, val_html) in enumerate(rows):
            branch = "└" if idx == len(rows) - 1 else "├"
            layout.addWidget(_tree_line(branch, label, val_html))

        # Metrics row (▶ 3.127   ♥ 216   💬 2)
        metrics = QLabel()
        metrics.setTextFormat(Qt.RichText)
        metrics.setMinimumHeight(24)
        metrics.setText(
            f"<div style='line-height:140%;'><span style='color:#94A3B8; font-size:12.5px;'>"
            f"▶&nbsp;<b style='color:#E2E8F0;'>{format_count(v.play_count)}</b>"
            f"&nbsp;&nbsp;&nbsp;♥&nbsp;<b style='color:#E2E8F0;'>{format_count(v.like_count)}</b>"
            f"&nbsp;&nbsp;&nbsp;💬&nbsp;<b style='color:#E2E8F0;'>{format_count(v.comment_count)}</b>"
            f"</span></div>"
        )
        metrics.setContentsMargins(16, 4, 0, 2)
        layout.addWidget(metrics)
        return box

    def _copy_text(self) -> None:
        QApplication.clipboard().setText(self._result.format_text(mode=self._mode))


class SettingsDialog(QDialog):
    """Settings modal for local proxy, cookie, API endpoint, and video count."""

    def __init__(self, settings: AppSettings, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Cài đặt — [K2D CHECK]")
        self.setMinimumWidth(470)
        self._settings = settings

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        title = QLabel("Cài đặt kết nối & kiểm tra")
        title.setStyleSheet("font-size:17px; font-weight:700;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignLeft)

        self.spin_videos = QSpinBox()
        self.spin_videos.setRange(1, 20)
        self.spin_videos.setValue(settings.videos_per_channel)
        form.addRow("Số video check / kênh:", self.spin_videos)

        self.spin_timeout = QSpinBox()
        self.spin_timeout.setRange(5, 60)
        self.spin_timeout.setSuffix(" giây")
        self.spin_timeout.setValue(settings.request_timeout)
        form.addRow("Timeout mỗi request:", self.spin_timeout)

        self.spin_delay = QSpinBox()
        self.spin_delay.setRange(0, 5000)
        self.spin_delay.setSingleStep(100)
        self.spin_delay.setSuffix(" ms")
        self.spin_delay.setValue(settings.request_delay_ms)
        form.addRow("Độ trễ giữa các video:", self.spin_delay)

        self.edit_proxy = QLineEdit(settings.proxy_url)
        self.edit_proxy.setPlaceholderText("Tùy chọn: http://user:pass@host:port")
        form.addRow("Proxy (tùy chọn):", self.edit_proxy)

        self.edit_cookie = QLineEdit(settings.tiktok_cookie)
        self.edit_cookie.setPlaceholderText("Tùy chọn: dán chuỗi Cookie TikTok Web")
        self.edit_cookie.setEchoMode(QLineEdit.PasswordEchoOnEdit)
        form.addRow("TikTok Cookie:", self.edit_cookie)

        self.edit_api_url = QLineEdit(settings.custom_api_url)
        self.edit_api_url.setPlaceholderText("Tùy chọn: URL API Check Passkey riêng của bạn")
        form.addRow("API Check riêng (URL):", self.edit_api_url)

        self.edit_api_key = QLineEdit(settings.custom_api_key)
        self.edit_api_key.setPlaceholderText("Tùy chọn: API Key / Bearer Token")
        self.edit_api_key.setEchoMode(QLineEdit.PasswordEchoOnEdit)
        form.addRow("API Key:", self.edit_api_key)

        layout.addLayout(form)

        privacy = QLabel(
            "• Tab Shadowban & Video trùng chạy trực tiếp qua dữ liệu công khai TikTok (không cần API).\n"
            "• Tab Passkey cần URL API Check riêng (trả JSON gồm: has_passkey, has_email, has_mobile, oauth_platforms, has_pwd).\n"
            "• Bảo mật: Cài đặt chỉ lưu tại config.json cạnh file .exe trên máy bạn, không đưa vào file zip gửi đi."
        )
        privacy.setWordWrap(True)
        privacy.setStyleSheet(f"color:{COLORS['text_muted']}; font-size:11.5px; line-height:140%;")
        layout.addWidget(privacy)

        btns = QHBoxLayout()
        btns.addStretch(1)

        cancel_btn = QPushButton("Hủy")
        cancel_btn.setObjectName("TopToolBtn")
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn)

        save_btn = QPushButton("Lưu cài đặt")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.setMinimumWidth(130)
        save_btn.clicked.connect(self.accept)
        btns.addWidget(save_btn)

        layout.addLayout(btns)

    def get_settings(self) -> AppSettings:
        return AppSettings(
            videos_per_channel=self.spin_videos.value(),
            request_timeout=self.spin_timeout.value(),
            request_delay_ms=self.spin_delay.value(),
            proxy_url=self.edit_proxy.text().strip(),
            tiktok_cookie=self.edit_cookie.text().strip(),
            custom_api_url=self.edit_api_url.text().strip(),
            custom_api_key=self.edit_api_key.text().strip(),
        )
