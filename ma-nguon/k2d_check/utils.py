# -*- coding: utf-8 -*-
"""Parsing, formatting, and encoding helpers for [K2D CHECK]."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, List, Optional
from urllib.parse import urlparse


@dataclass
class ParsedTarget:
    raw: str
    kind: str  # "username" | "video" | "short_url" | "invalid"
    username: str = ""
    video_id: str = ""
    url: str = ""


_USERNAME_RE = re.compile(r"^[A-Za-z0-9._]{2,24}$")
_VIDEO_PATH_RE = re.compile(r"/@([A-Za-z0-9._]+)/+(?:video|photo)/(\d+)")
_VIDEO_ID_ONLY_RE = re.compile(r"/(?:video|photo)/(\d+)")
_PROFILE_PATH_RE = re.compile(r"/@([A-Za-z0-9._]+)")
_NUMERIC_ID_RE = re.compile(r"^\d{15,22}$")


COUNTRY_NAMES = {
    "VN": "Việt Nam",
    "US": "Hoa Kỳ",
    "GB": "Anh",
    "UK": "Anh",
    "JP": "Nhật Bản",
    "KR": "Hàn Quốc",
    "TH": "Thái Lan",
    "ID": "Indonesia",
    "MY": "Malaysia",
    "SG": "Singapore",
    "PH": "Philippines",
    "DE": "Đức",
    "FR": "Pháp",
    "CA": "Canada",
    "AU": "Úc",
    "BR": "Brazil",
    "MX": "Mexico",
    "RU": "Nga",
    "TW": "Đài Loan",
    "HK": "Hồng Kông",
    "CN": "Trung Quốc",
    "ES": "Tây Ban Nha",
    "IT": "Ý",
    "IN": "Ấn Độ",
}

OAUTH_LABELS = {
    "google": "Google",
    "google_web": "Google",
    "facebook": "Facebook",
    "apple": "Apple",
    "twitter": "X (Twitter)",
    "line": "LINE",
    "kakaotalk": "KakaoTalk",
    "kakao": "KakaoTalk",
    "vk": "VK",
    "instagram": "Instagram",
}


def parse_input_lines(text: str) -> List[str]:
    """Split multi-line input into unique, stripped non-empty targets."""
    seen = set()
    items: List[str] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        key = line.lstrip("@").lower()
        if key not in seen:
            seen.add(key)
            items.append(line)
    return items


def parse_tiktok_target(raw: str) -> ParsedTarget:
    """Parse a TikTok username, profile URL, video URL, short link, or raw video ID."""
    text = (raw or "").strip()
    if not text:
        return ParsedTarget(raw=raw, kind="invalid")

    # Direct numeric video ID
    if _NUMERIC_ID_RE.match(text):
        return ParsedTarget(
            raw=text,
            kind="video",
            video_id=text,
            url=f"https://www.tiktok.com/video/{text}",
        )

    # URL input (with or without scheme)
    lowered = text.lower()
    if "tiktok.com" in lowered or lowered.startswith(("http://", "https://")):
        url_str = text if lowered.startswith(("http://", "https://")) else f"https://{text}"
        parsed = urlparse(url_str)
        host = (parsed.netloc or "").lower()
        path = parsed.path or ""

        if any(short_host in host for short_host in ("vt.tiktok.com", "vm.tiktok.com", "m.tiktok.com/v/")):
            return ParsedTarget(raw=text, kind="short_url", url=url_str)

        if host.endswith("tiktok.com") and path.startswith("/t/"):
            return ParsedTarget(raw=text, kind="short_url", url=url_str)

        m_video = _VIDEO_PATH_RE.search(path)
        if m_video:
            uname, vid = m_video.group(1), m_video.group(2)
            return ParsedTarget(
                raw=text,
                kind="video",
                username=uname,
                video_id=vid,
                url=f"https://www.tiktok.com/@{uname}/video/{vid}",
            )

        m_vid_only = _VIDEO_ID_ONLY_RE.search(path)
        if m_vid_only:
            vid = m_vid_only.group(1)
            return ParsedTarget(
                raw=text,
                kind="video",
                video_id=vid,
                url=f"https://www.tiktok.com/video/{vid}",
            )

        m_prof = _PROFILE_PATH_RE.search(path)
        if m_prof:
            uname = m_prof.group(1)
            return ParsedTarget(
                raw=text,
                kind="username",
                username=uname,
                url=f"https://www.tiktok.com/@{uname}",
            )

        # Fallback: maybe short path like tiktok.com/username
        seg = path.strip("/").split("/")[0] if path.strip("/") else ""
        if seg and _USERNAME_RE.match(seg):
            return ParsedTarget(
                raw=text,
                kind="username",
                username=seg,
                url=f"https://www.tiktok.com/@{seg}",
            )
        return ParsedTarget(raw=text, kind="short_url", url=url_str)

    # Plain username (with or without leading @)
    handle = text.lstrip("@").strip()
    if _USERNAME_RE.match(handle):
        return ParsedTarget(
            raw=text,
            kind="username",
            username=handle,
            url=f"https://www.tiktok.com/@{handle}",
        )

    return ParsedTarget(raw=text, kind="invalid")


def country_code_to_flag(code: str) -> str:
    """Convert 2-letter ISO code like 'VN' to regional indicator flag emoji."""
    cc = (code or "").strip().upper()
    if len(cc) != 2 or not cc.isalpha():
        return "🌐"
    return chr(0x1F1E6 + ord(cc[0]) - ord("A")) + chr(0x1F1E6 + ord(cc[1]) - ord("A"))


def format_geo(code: str) -> str:
    cc = (code or "").strip().upper()
    if not cc:
        return "Không rõ"
    return f"{country_code_to_flag(cc)} {cc}"


def format_count(value: Any) -> str:
    """Format integer count with Vietnamese dot separator (e.g. 3.127)."""
    try:
        n = int(value or 0)
    except (TypeError, ValueError):
        return "0"
    return f"{n:,}".replace(",", ".")


def format_oauth_name(raw_name: str) -> str:
    key = (raw_name or "").strip().lower()
    if not key:
        return ""
    return OAUTH_LABELS.get(key, raw_name.strip().capitalize())


def xor_encrypt_tiktok(text: str, key: int = 0x05) -> str:
    """TikTok passport mix_mode=1 XOR hex obfuscation helper."""
    return "".join(f"{b ^ key:02x}" for b in text.encode("utf-8"))


def safe_json_loads(raw: Any, default: Any = None) -> Any:
    if isinstance(raw, (dict, list)):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return {} if default is None else default
    try:
        return json.loads(raw)
    except Exception:
        return {} if default is None else default


def safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def normalize_title_for_match(title: str) -> str:
    """Normalize caption text for internal duplicate cross-check."""
    cleaned = re.sub(r"#\S+", "", title or "").lower()
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned
