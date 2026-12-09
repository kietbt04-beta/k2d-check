# -*- coding: utf-8 -*-
"""Data models for [K2D CHECK]."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class AppSettings:
    """User-configurable runtime settings stored locally next to the exe."""

    videos_per_channel: int = 5
    request_timeout: int = 15
    request_delay_ms: int = 400
    proxy_url: str = ""
    tiktok_cookie: str = ""
    custom_api_url: str = ""
    custom_api_key: str = ""

    def to_dict(self) -> dict:
        return {
            "videos_per_channel": self.videos_per_channel,
            "request_timeout": self.request_timeout,
            "request_delay_ms": self.request_delay_ms,
            "proxy_url": self.proxy_url,
            "tiktok_cookie": self.tiktok_cookie,
            "custom_api_url": self.custom_api_url,
            "custom_api_key": self.custom_api_key,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AppSettings":
        if not isinstance(data, dict):
            return cls()
        videos = int(data.get("videos_per_channel", 5) or 5)
        videos = max(1, min(20, videos))
        timeout = int(data.get("request_timeout", 15) or 15)
        timeout = max(5, min(60, timeout))
        delay = int(data.get("request_delay_ms", 400) or 400)
        delay = max(0, min(5000, delay))
        return cls(
            videos_per_channel=videos,
            request_timeout=timeout,
            request_delay_ms=delay,
            proxy_url=str(data.get("proxy_url", "") or "").strip(),
            tiktok_cookie=str(data.get("tiktok_cookie", "") or "").strip(),
            custom_api_url=str(data.get("custom_api_url", "") or "").strip(),
            custom_api_key=str(data.get("custom_api_key", "") or "").strip(),
        )


@dataclass
class PasskeyResult:
    """Result for a single account in the Check Passkey tab."""

    query: str
    username: str
    nickname: str = ""
    follower_count: Optional[int] = None
    account_exists: Optional[bool] = None
    has_passkey: Optional[bool] = None
    has_email: Optional[bool] = None
    has_phone: Optional[bool] = None
    oauth_platforms: List[str] = field(default_factory=list)
    has_oauth: Optional[bool] = None
    has_password: Optional[bool] = None
    masked_email: str = ""
    masked_phone: str = ""
    source: str = ""
    status: str = "ok"  # ok | warning | error | not_found
    note: str = ""

    def format_text(self) -> str:
        handle = f"@{self.username}" if self.username else self.query
        lines = [handle]
        if self.status == "not_found":
            lines.append(f"└ Trạng thái: Không tìm thấy tài khoản ({self.note})")
            return "\n".join(lines)
        if self.status == "error" and self.has_passkey is None and self.has_email is None:
            lines.append(f"└ Trạng thái: {self.note or 'Không thể kiểm tra'}")
            return "\n".join(lines)

        def fmt_bool(val: Optional[bool]) -> str:
            if val is True:
                return "CÓ ✅"
            if val is False:
                return "KHÔNG ❌"
            return "CHƯA RÕ ⚠"

        oauth_text = ", ".join(self.oauth_platforms) if self.oauth_platforms else fmt_bool(self.has_oauth)
        email_suffix = f" ({self.masked_email})" if self.masked_email else ""
        phone_suffix = f" ({self.masked_phone})" if self.masked_phone else ""

        lines.append(f"├ Passkey: {fmt_bool(self.has_passkey)}")
        lines.append(f"├ Email: {fmt_bool(self.has_email)}{email_suffix}")
        lines.append(f"├ SĐT: {fmt_bool(self.has_phone)}{phone_suffix}")
        lines.append(f"├ OAuth: {oauth_text}")
        lines.append(f"└ Mật khẩu: {fmt_bool(self.has_password)}")
        if self.note:
            lines.append(f"  Ghi chú: {self.note}")
        return "\n".join(lines)


@dataclass
class VideoCheckResult:
    """Result for a single TikTok video (used by Shadowban and Video trùng tabs)."""

    index: int
    video_id: str
    title: str
    video_url: str
    author_username: str = ""
    # Duplicate status: "original" | "duplicate" | "unknown"
    duplicate_status: str = "unknown"
    duplicate_reason: str = ""
    original_video_id: str = ""
    original_video_url: str = ""
    # Shadowban status: "no" | "yes" | "suspect" | "private" | "unknown"
    shadowban_status: str = "unknown"
    shadowban_reason: str = ""
    geo: str = ""
    device: str = "Không rõ"
    play_count: int = 0
    like_count: int = 0
    comment_count: int = 0
    share_count: int = 0
    create_time: int = 0
    source: str = ""


@dataclass
class ChannelCheckResult:
    """Grouped result for a TikTok channel or direct video query."""

    query: str
    username: str
    nickname: str = ""
    is_single_video: bool = False
    account_shadowban: str = "unknown"  # no | yes | suspect | banned | private | unknown
    account_note: str = ""
    follower_count: Optional[int] = None
    videos: List[VideoCheckResult] = field(default_factory=list)
    status: str = "ok"  # ok | warning | error | not_found
    error_message: str = ""

    @property
    def total_videos(self) -> int:
        return len(self.videos)

    @property
    def duplicate_count(self) -> int:
        return sum(1 for v in self.videos if v.duplicate_status == "duplicate")

    @property
    def ban_count(self) -> int:
        return sum(1 for v in self.videos if v.shadowban_status in ("yes", "suspect"))

    @property
    def ok_count(self) -> int:
        return sum(1 for v in self.videos if v.shadowban_status == "no")

    def summary_text(self) -> str:
        return (
            f"{self.total_videos} video · "
            f"Trùng {self.duplicate_count} · "
            f"Ban {self.ban_count} · "
            f"OK {self.ok_count}"
        )

    def format_text(self, mode: str = "duplicate") -> str:
        from .utils import format_count, format_geo

        header = f"@{self.username}" if self.username else self.query
        lines = [f"{header}   [{self.summary_text()}]"]
        if self.status != "ok" and not self.videos:
            lines.append(f"└ Lỗi: {self.error_message or self.account_note or 'Không lấy được dữ liệu'}")
            return "\n".join(lines)

        if self.account_note:
            lines.append(f"  Trạng thái kênh: {self.account_note}")

        for v in self.videos:
            title_clean = v.title.strip() or f"Video {v.video_id}"
            lines.append(f"\n🎬 Video {v.index} — {title_clean}")
            if mode == "duplicate":
                dup_label = {
                    "original": "BẢN GỐC ✅",
                    "duplicate": "TRÙNG ⚠️",
                }.get(v.duplicate_status, "CHƯA RÕ ⚠")
                lines.append(f"├ Trùng: {dup_label}")
            sb_label = {
                "no": "KHÔNG ✅",
                "yes": "CÓ ❌",
                "suspect": "NGHI NGỜ ⚠️",
                "private": "RIÊNG TƯ 🔒",
            }.get(v.shadowban_status, "CHƯA RÕ ⚠")
            if v.shadowban_reason and v.shadowban_status in ("yes", "suspect"):
                sb_label = f"{sb_label} ({v.shadowban_reason})"
            lines.append(f"├ Shadowban: {sb_label}")
            lines.append(f"├ GEO: {format_geo(v.geo)}")
            if v.original_video_url and v.duplicate_status == "duplicate":
                lines.append(f"├ Thiết bị: {v.device}")
                lines.append(f"└ Gốc: {v.original_video_url}")
            else:
                lines.append(f"└ Thiết bị: {v.device}")
            lines.append(
                f"  ▶ {format_count(v.play_count)}   ♥ {format_count(v.like_count)}   💬 {format_count(v.comment_count)}"
            )
        return "\n".join(lines)
