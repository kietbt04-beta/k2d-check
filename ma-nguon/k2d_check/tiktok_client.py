# -*- coding: utf-8 -*-
"""TikTok checking engine for [K2D CHECK].

Uses yt-dlp's TikTok extractors (TikTokUserIE & TikTokIE) for reliable live public
channel & video metadata (Shadowban, Video trùng, GEO, Device, stats, FileHash,
penaltyContext, indexEnabled, isProhibited, isReviewing) plus optional Custom API /
Proxy / Cookie configuration.

Never fabricates results and never attempts to bypass CAPTCHAs or private auth controls.
"""

from __future__ import annotations

import itertools
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests
import yt_dlp
from yt_dlp.extractor.tiktok import TikTokIE, TikTokUserIE

from .models import (
    AppSettings,
    ChannelCheckResult,
    PasskeyResult,
    VideoCheckResult,
)
from .utils import (
    ParsedTarget,
    format_oauth_name,
    normalize_title_for_match,
    parse_tiktok_target,
    safe_int,
    safe_json_loads,
)

DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


class _QuietYtdlpLogger:
    def debug(self, msg: str) -> None:
        pass

    def info(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


class TikTokClient:
    """Live TikTok checker powered by yt-dlp extractors + optional Custom API."""

    def __init__(self, settings: Optional[AppSettings] = None) -> None:
        self.settings = settings or AppSettings()
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": DESKTOP_UA,
                "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
            }
        )
        if self.settings.proxy_url:
            self.session.proxies = {
                "http": self.settings.proxy_url,
                "https": self.settings.proxy_url,
            }
        if self.settings.tiktok_cookie:
            self.session.headers["Cookie"] = self.settings.tiktok_cookie

        self._ydl: Optional[yt_dlp.YoutubeDL] = None
        self._user_ie: Optional[TikTokUserIE] = None
        self._video_ie: Optional[TikTokIE] = None

    @property
    def timeout(self) -> int:
        return self.settings.request_timeout

    def _get_ydl(self, playlist_end: int = 10) -> yt_dlp.YoutubeDL:
        opts: Dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "playlistend": max(1, playlist_end),
            "socket_timeout": self.timeout,
            "logger": _QuietYtdlpLogger(),
        }
        if self.settings.proxy_url:
            opts["proxy"] = self.settings.proxy_url
        if self.settings.tiktok_cookie:
            opts["http_headers"] = {"Cookie": self.settings.tiktok_cookie}
        return yt_dlp.YoutubeDL(opts)

    def _get_video_ie(self) -> TikTokIE:
        if self._video_ie is None:
            self._ydl = self._get_ydl(playlist_end=5)
            self._video_ie = TikTokIE(self._ydl)
        return self._video_ie

    def close(self) -> None:
        try:
            self.session.close()
        except Exception:
            pass
        if self._ydl is not None:
            try:
                self._ydl.close()
            except Exception:
                pass
            self._ydl = None
            self._user_ie = None
            self._video_ie = None

    # ------------------------------------------------------------------
    # URL / Target resolution
    # ------------------------------------------------------------------
    def resolve_target(self, raw: str) -> ParsedTarget:
        target = parse_tiktok_target(raw)
        if target.kind != "short_url" or not target.url:
            return target
        try:
            resp = self.session.get(
                target.url,
                allow_redirects=True,
                timeout=self.timeout,
                headers={"User-Agent": DESKTOP_UA},
            )
            final_url = resp.url or target.url
            resolved = parse_tiktok_target(final_url)
            if resolved.kind != "invalid":
                resolved.raw = raw
                return resolved
        except requests.RequestException:
            pass
        return target

    # ------------------------------------------------------------------
    # Public API 1: Check Passkey
    # ------------------------------------------------------------------
    def check_passkey(self, raw_query: str) -> PasskeyResult:
        target = self.resolve_target(raw_query)
        if target.kind == "invalid":
            return PasskeyResult(
                query=raw_query,
                username="",
                status="error",
                note="Định dạng không hợp lệ. Vui lòng nhập username hoặc link profile TikTok.",
            )

        username = target.username
        if not username and target.kind == "video" and target.video_id:
            detail = self._fetch_video_live(target.video_id, target.url)
            if detail and detail.get("author_username"):
                username = detail["author_username"]

        if not username:
            return PasskeyResult(
                query=raw_query,
                username="",
                status="error",
                note="Không trích xuất được username từ link đã nhập.",
            )

        # 1) Verify public profile existence & stats via yt-dlp live extractor
        profile_info = self._fetch_profile_summary(username)
        if profile_info.get("exists") is False:
            return PasskeyResult(
                query=raw_query,
                username=username,
                account_exists=False,
                status="not_found",
                note=profile_info.get("note") or "Tài khoản không tồn tại, đã bị khóa hoặc đặt riêng tư.",
            )

        # 2) If user configured a Custom API Endpoint in Settings, query it for Passkey / auth ways
        if self.settings.custom_api_url:
            custom_res = self._check_passkey_via_custom_api(raw_query, username, profile_info)
            if custom_res is not None:
                return custom_res

        # 3) TikTok does not expose private authentication factors (Passkey/Email/SĐT/OAuth/Mật khẩu)
        # on any public API or public webpage. Report verified account status honestly.
        return PasskeyResult(
            query=raw_query,
            username=username,
            nickname=profile_info.get("nickname", ""),
            follower_count=profile_info.get("followers"),
            account_exists=profile_info.get("exists"),
            status="warning",
            source="tiktok_public",
            note=(
                "TikTok không công khai thông tin đăng nhập riêng tư (Passkey / Email / SĐT / OAuth / Mật khẩu) "
                "qua API công khai. Để xem đầy đủ các mục này, vui lòng nhập URL API Check riêng trong ⚙ Cài đặt. "
                "Hai tab Shadowban và Video trùng hoạt động trực tiếp không cần API."
            ),
        )

    def _check_passkey_via_custom_api(
        self, raw_query: str, username: str, profile_info: Dict[str, Any]
    ) -> Optional[PasskeyResult]:
        base = self.settings.custom_api_url.rstrip("/")
        headers = {"Accept": "application/json", "User-Agent": DESKTOP_UA}
        if self.settings.custom_api_key:
            headers["Authorization"] = f"Bearer {self.settings.custom_api_key}"
            headers["X-API-Key"] = self.settings.custom_api_key

        try:
            resp = self.session.post(
                base,
                json={"action": "passkey", "username": username, "query": raw_query},
                headers=headers,
                timeout=self.timeout,
            )
            if resp.status_code == 405:
                resp = self.session.get(
                    base,
                    params={"action": "passkey", "username": username},
                    headers=headers,
                    timeout=self.timeout,
                )
            data = resp.json()
        except Exception as exc:
            return PasskeyResult(
                query=raw_query,
                username=username,
                nickname=profile_info.get("nickname", ""),
                follower_count=profile_info.get("followers"),
                account_exists=profile_info.get("exists"),
                status="error",
                source="custom_api",
                note=f"Lỗi gọi API Check tùy chỉnh: {exc}",
            )

        payload = (
            data.get("data")
            if isinstance(data, dict) and isinstance(data.get("data"), dict)
            else data
        )
        if not isinstance(payload, dict):
            return None

        res = self._parse_passport_ways_to_result(
            raw_query=raw_query,
            username=username,
            data=payload,
            source="custom_api",
            account_exists=profile_info.get("exists", True),
        )
        res.nickname = profile_info.get("nickname", "")
        res.follower_count = profile_info.get("followers")
        return res

    @staticmethod
    def _parse_passport_ways_to_result(
        raw_query: str,
        username: str,
        data: Dict[str, Any],
        source: str,
        account_exists: Optional[bool] = True,
    ) -> PasskeyResult:
        """Normalize Custom API / Passport JSON dict into a PasskeyResult."""
        nested = data.get("available_ways") if isinstance(data.get("available_ways"), dict) else data

        def pick_bool(*keys: str) -> Optional[bool]:
            for k in keys:
                if k in nested and nested[k] is not None:
                    v = nested[k]
                    if isinstance(v, bool):
                        return v
                    if isinstance(v, (int, float)):
                        return bool(v)
                    if isinstance(v, str):
                        lv = v.strip().lower()
                        if lv in ("1", "true", "yes", "co", "có"):
                            return True
                        if lv in ("0", "false", "no", "khong", "không"):
                            return False
            return None

        has_passkey = pick_bool("has_passkey", "passkey", "is_passkey", "fido2", "has_fido2")
        masked_email = str(nested.get("email") or nested.get("masked_email") or "").strip()
        has_email = pick_bool("has_email", "email_verified")
        if has_email is None and masked_email:
            has_email = True

        masked_phone = str(
            nested.get("mobile") or nested.get("phone") or nested.get("masked_mobile") or ""
        ).strip()
        has_phone = pick_bool("has_mobile", "has_phone", "has_sdt", "sdt")
        if has_phone is None and masked_phone:
            has_phone = True

        has_password = pick_bool("has_pwd", "has_password", "password")

        raw_oauth = (
            nested.get("oauth_platforms")
            or nested.get("oauth")
            or nested.get("third_party")
            or []
        )
        platforms: List[str] = []
        if isinstance(raw_oauth, list):
            for p in raw_oauth:
                if isinstance(p, str):
                    lbl = format_oauth_name(p)
                    if lbl and lbl not in platforms:
                        platforms.append(lbl)
                elif isinstance(p, dict):
                    lbl = format_oauth_name(str(p.get("platform") or p.get("name") or ""))
                    if lbl and lbl not in platforms:
                        platforms.append(lbl)
        elif isinstance(raw_oauth, str) and raw_oauth.strip():
            for part in re.split(r"[,;/]+", raw_oauth):
                lbl = format_oauth_name(part)
                if lbl and lbl.lower() not in ("khong", "không", "none", "false", "0"):
                    if lbl not in platforms:
                        platforms.append(lbl)

        has_oauth = pick_bool("has_oauth")
        if platforms:
            has_oauth = True
        elif has_oauth is None and "oauth_platforms" in nested:
            has_oauth = False

        return PasskeyResult(
            query=raw_query,
            username=username,
            account_exists=account_exists,
            has_passkey=has_passkey,
            has_email=has_email,
            has_phone=has_phone,
            oauth_platforms=platforms,
            has_oauth=has_oauth,
            has_password=has_password,
            masked_email=masked_email,
            masked_phone=masked_phone,
            source=source,
            status="ok",
            note=str(nested.get("note") or ""),
        )

    # ------------------------------------------------------------------
    # Public API 2 & 3: Check Shadowban & Check Video trùng
    # ------------------------------------------------------------------
    def check_channel_or_video(
        self,
        raw_query: str,
        mode: str = "duplicate",
        videos_limit: Optional[int] = None,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> ChannelCheckResult:
        """Check a TikTok channel or single video live using yt-dlp extractors."""
        limit = max(1, min(20, videos_limit or self.settings.videos_per_channel))
        target = self.resolve_target(raw_query)

        if target.kind == "invalid":
            return ChannelCheckResult(
                query=raw_query,
                username="",
                status="error",
                error_message="Định dạng không hợp lệ. Nhập username (@user), link profile hoặc link video TikTok.",
            )

        # Single video mode
        if target.kind == "video" and target.video_id:
            if progress_cb:
                progress_cb(f"Đang kiểm tra video {target.video_id}...")
            raw_v = self._fetch_video_live(target.video_id, target.url)
            if not raw_v:
                return ChannelCheckResult(
                    query=raw_query,
                    username=target.username,
                    is_single_video=True,
                    status="error",
                    error_message=(
                        "Không lấy được dữ liệu video (có thể video đã bị xóa, riêng tư, "
                        "hoặc mạng đang bị gián đoạn)."
                    ),
                )
            video_res = self._build_video_result(index=1, raw_item=raw_v)
            uname = video_res.author_username or target.username
            return ChannelCheckResult(
                query=raw_query,
                username=uname,
                nickname=str(raw_v.get("author_nickname") or ""),
                follower_count=raw_v.get("author_followers"),
                is_single_video=True,
                account_shadowban=video_res.shadowban_status,
                videos=[video_res],
                status="ok",
            )

        # Channel mode
        username = target.username
        if progress_cb:
            progress_cb(f"Đang lấy {limit} video mới nhất của @{username}...")

        raw_entries, fetch_err, is_not_found = self._fetch_channel_entries_ytdlp(username, limit)
        if not raw_entries:
            if is_not_found:
                return ChannelCheckResult(
                    query=raw_query,
                    username=username,
                    account_shadowban="banned",
                    account_note="Không tìm thấy kênh, kênh bị khóa hoặc đang ở chế độ Riêng tư.",
                    status="not_found",
                    error_message=fetch_err
                    or "Không tìm thấy kênh TikTok này (hoặc kênh ở chế độ riêng tư / chưa đăng video).",
                )
            return ChannelCheckResult(
                query=raw_query,
                username=username,
                status="error",
                error_message=fetch_err
                or "Không lấy được danh sách video của kênh (kiểm tra kết nối mạng hoặc tên kênh).",
            )

        # Enrich each video with live TikTok web itemStruct via TikTokIE
        enriched_raws: List[Dict[str, Any]] = []
        nickname = ""
        followers: Optional[int] = None
        for idx, base_item in enumerate(raw_entries[:limit], start=1):
            vid = str(base_item.get("video_id") or "")
            vurl = str(base_item.get("video_url") or "")
            if progress_cb:
                progress_cb(f"@{username}: phân tích video {idx}/{min(len(raw_entries), limit)}...")
            merged = dict(base_item)
            if vid:
                deep = self._fetch_video_live(vid, vurl)
                if deep:
                    merged = self._merge_video_dicts(merged, deep)
                    if not nickname and deep.get("author_nickname"):
                        nickname = str(deep["author_nickname"])
                    if followers is None and deep.get("author_followers") is not None:
                        followers = safe_int(deep["author_followers"])
            enriched_raws.append(merged)
            if self.settings.request_delay_ms > 0 and idx < min(len(raw_entries), limit):
                time.sleep(self.settings.request_delay_ms / 1000.0)

        results = [
            self._build_video_result(index=i, raw_item=item)
            for i, item in enumerate(enriched_raws, start=1)
        ]
        # Cross-check internal duplicates (by FileHash and caption+duration) within channel batch
        self._apply_batch_duplicate_check(results, enriched_raws)

        ban_cnt = sum(1 for v in results if v.shadowban_status == "yes")
        suspect_cnt = sum(1 for v in results if v.shadowban_status == "suspect")
        if ban_cnt > 0:
            acc_sb = "yes"
            acc_note = f"Phát hiện {ban_cnt}/{len(results)} video có dấu hiệu bị hạn chế / shadowban."
        elif suspect_cnt >= max(2, (len(results) + 1) // 2):
            acc_sb = "suspect"
            acc_note = f"Nghi ngờ bóp tương tác ({suspect_cnt}/{len(results)} video đăng >6h nhưng <100 view)."
        else:
            acc_sb = "no"
            acc_note = "Kênh hoạt động bình thường (video được lập chỉ mục & không bị cấm hiển thị)."

        return ChannelCheckResult(
            query=raw_query,
            username=username,
            nickname=nickname or (results[0].author_username if results else ""),
            follower_count=followers,
            account_shadowban=acc_sb,
            account_note=acc_note,
            videos=results,
            status="ok",
        )

    # ------------------------------------------------------------------
    # Live data fetchers (yt-dlp TikTokUserIE & TikTokIE)
    # ------------------------------------------------------------------
    def _fetch_profile_summary(self, username: str) -> Dict[str, Any]:
        """Verify live @username existence and public profile stats via yt-dlp."""
        entries, err_msg, is_not_found = self._fetch_channel_entries_ytdlp(username, limit=1)
        if entries:
            first = entries[0]
            nickname = str(first.get("author_nickname") or "")
            followers: Optional[int] = None
            vid = str(first.get("video_id") or "")
            vurl = str(first.get("video_url") or "")
            if vid:
                deep = self._fetch_video_live(vid, vurl)
                if deep:
                    if deep.get("author_nickname"):
                        nickname = str(deep["author_nickname"])
                    if deep.get("author_followers") is not None:
                        followers = safe_int(deep["author_followers"])
            return {
                "exists": True,
                "private": False,
                "nickname": nickname,
                "followers": followers,
                "note": "",
            }

        if is_not_found:
            return {
                "exists": False,
                "private": False,
                "nickname": "",
                "followers": None,
                "note": err_msg or "Tài khoản không tồn tại, bị khóa hoặc ở chế độ riêng tư.",
            }

        return {"exists": None, "nickname": "", "followers": None, "note": err_msg}

    def _fetch_channel_entries_ytdlp(
        self, username: str, limit: int
    ) -> Tuple[List[Dict[str, Any]], str, bool]:
        """Extract latest N videos from https://www.tiktok.com/@<username> using TikTokUserIE."""
        url = f"https://www.tiktok.com/@{username}"
        ydl = self._get_ydl(playlist_end=limit)
        try:
            user_ie = TikTokUserIE(ydl)
            info = user_ie.extract(url)
            raw_entries = info.get("entries") if isinstance(info, dict) else None
            if raw_entries is None:
                return [], "Kênh không có video công khai nào.", False
            items = list(itertools.islice(raw_entries, limit))
            if not items:
                return [], "Kênh chưa có video công khai nào.", False
            normalized = [
                self._normalize_ytdlp_flat_entry(e, default_username=username)
                for e in items
                if isinstance(e, dict)
            ]
            return normalized, "", False
        except Exception as exc:
            msg = str(exc)
            lower = msg.lower()
            if (
                "unable to extract secondary user id" in lower
                or "private" in lower
                or "not found" in lower
                or "404" in lower
            ):
                return (
                    [],
                    "Không tìm thấy kênh, hoặc kênh đang ở chế độ Riêng tư / bị khóa.",
                    True,
                )
            if "getaddrinfo" in lower or "connection" in lower or "timed out" in lower:
                return [], "Không thể kết nối tới TikTok (kiểm tra mạng hoặc Proxy).", False
            return [], f"Lỗi lấy dữ liệu kênh từ TikTok: {msg[:180]}", False
        finally:
            try:
                ydl.close()
            except Exception:
                pass

    def _fetch_video_live(self, video_id: str, video_url: str) -> Optional[Dict[str, Any]]:
        """Fetch live TikTok web itemStruct for a single video via TikTokIE."""
        url = video_url or f"https://www.tiktok.com/video/{video_id}"
        try:
            ie = self._get_video_ie()
            raw_web, _status = ie._extract_web_data_and_status(url, video_id)
            if isinstance(raw_web, dict) and raw_web.get("id"):
                return self._normalize_web_item_struct(raw_web)
        except Exception:
            pass
        return None

    # ------------------------------------------------------------------
    # Normalization & Merging
    # ------------------------------------------------------------------
    @staticmethod
    def _normalize_ytdlp_flat_entry(
        entry: Dict[str, Any], default_username: str = ""
    ) -> Dict[str, Any]:
        vid = str(entry.get("id") or "")
        uname = str(entry.get("uploader") or default_username or "").lstrip("@")
        vurl = str(
            entry.get("url")
            or (f"https://www.tiktok.com/@{uname}/video/{vid}" if uname and vid else f"https://www.tiktok.com/video/{vid}")
        )
        return {
            "video_id": vid,
            "title": str(entry.get("description") or entry.get("title") or "").strip(),
            "author_username": uname,
            "author_nickname": str(entry.get("channel") or ""),
            "video_url": vurl,
            "geo": "",
            "play_count": safe_int(entry.get("view_count")),
            "like_count": safe_int(entry.get("like_count")),
            "comment_count": safe_int(entry.get("comment_count")),
            "share_count": safe_int(entry.get("repost_count")),
            "create_time": safe_int(entry.get("timestamp")),
            "duration": safe_int(entry.get("duration")),
            "source": "ytdlp_channel",
            "has_deep_flags": False,
        }

    @staticmethod
    def _normalize_web_item_struct(
        item: Dict[str, Any], default_username: str = ""
    ) -> Dict[str, Any]:
        vid = str(item.get("id") or "")
        author = item.get("author") if isinstance(item.get("author"), dict) else {}
        author_stats = item.get("authorStats") if isinstance(item.get("authorStats"), dict) else {}
        uname = str(author.get("uniqueId") or default_username or "").lstrip("@")
        stats = item.get("stats") if isinstance(item.get("stats"), dict) else {}
        music = item.get("music") if isinstance(item.get("music"), dict) else {}
        video_obj = item.get("video") if isinstance(item.get("video"), dict) else {}
        play_addr = video_obj.get("PlayAddrStruct") if isinstance(video_obj.get("PlayAddrStruct"), dict) else {}
        penalty = item.get("penaltyContext") if isinstance(item.get("penaltyContext"), dict) else {}
        item_control = item.get("item_control") if isinstance(item.get("item_control"), dict) else {}
        duet_info = item.get("duetInfo") if isinstance(item.get("duetInfo"), dict) else {}
        warn_info = item.get("warnInfo") if isinstance(item.get("warnInfo"), list) else []

        # Device detection from video/encoding/metadata clues
        device = TikTokClient._detect_device_from_web_item(item, video_obj)

        # Original item / Duet / Stitch clues
        duet_from = str(duet_info.get("duetFromId") or "").strip()
        if duet_from in ("0", vid):
            duet_from = ""

        display_penalty_type = str(penalty.get("display_penalty_type") or "0")
        display_policy = safe_int(penalty.get("display_policy"), 0)

        return {
            "video_id": vid,
            "title": str(item.get("desc") or "").strip(),
            "author_username": uname,
            "author_nickname": str(author.get("nickname") or ""),
            "author_followers": safe_int(author_stats.get("followerCount")) if "followerCount" in author_stats else None,
            "video_url": f"https://www.tiktok.com/@{uname}/video/{vid}" if uname and vid else f"https://www.tiktok.com/video/{vid}",
            "geo": str(item.get("locationCreated") or "").upper(),
            "device": device,
            "play_count": safe_int(stats.get("playCount")),
            "like_count": safe_int(stats.get("diggCount")),
            "comment_count": safe_int(stats.get("commentCount")),
            "share_count": safe_int(stats.get("shareCount")),
            "create_time": safe_int(item.get("createTime")),
            "duration": safe_int(video_obj.get("duration")),
            "file_hash": str(play_addr.get("FileHash") or ""),
            "music_id": str(music.get("id") or ""),
            "music_original": music.get("original"),
            "private_item": bool(item.get("privateItem")) or bool(item.get("secret")),
            "is_prohibited": bool(item.get("isProhibited")),
            "in_reviewing": bool(item.get("isReviewing")),
            "take_down": safe_int(item.get("takeDown")),
            "index_enabled": item.get("indexEnabled"),
            "is_classified": bool(item.get("isContentClassified")),
            "share_enabled": item.get("shareEnabled"),
            "allow_share": item.get("shareEnabled"),
            "can_repost": item_control.get("can_repost"),
            "display_penalty_type": display_penalty_type,
            "display_policy": display_policy,
            "warn_count": len(warn_info),
            "duet_from_item_id": duet_from,
            "is_aigc": bool(item.get("IsAigc")),
            "source": "tiktok_web_live",
            "has_deep_flags": True,
        }

    @staticmethod
    def _normalize_aweme_detail(aweme: Dict[str, Any]) -> Dict[str, Any]:
        """Also kept for compatibility with raw aweme_detail payloads / tests."""
        vid = str(aweme.get("aweme_id") or "")
        author = aweme.get("author") if isinstance(aweme.get("author"), dict) else {}
        uname = str(author.get("unique_id") or "").lstrip("@")
        stats = aweme.get("statistics") if isinstance(aweme.get("statistics"), dict) else {}
        status = aweme.get("status") if isinstance(aweme.get("status"), dict) else {}
        misc = safe_json_loads(aweme.get("misc_info"), {})
        if not isinstance(misc, dict):
            misc = {}
        source_info = aweme.get("source_info") if isinstance(aweme.get("source_info"), dict) else {}
        video_obj = aweme.get("video") if isinstance(aweme.get("video"), dict) else {}
        music = aweme.get("music") if isinstance(aweme.get("music"), dict) else {}
        item_control = aweme.get("item_control") if isinstance(aweme.get("item_control"), dict) else {}

        device = TikTokClient._detect_device(aweme, misc, source_info)

        orig_id = ""
        for candidate in (
            aweme.get("original_item_id"),
            aweme.get("origin_item_id"),
            aweme.get("repost_from_item_id"),
            aweme.get("duet_from_item_id"),
            aweme.get("stitch_from_item_id"),
            misc.get("original_item_id"),
            misc.get("origin_item_id"),
            misc.get("duet_from_item_id"),
        ):
            c_str = str(candidate or "").strip()
            if c_str and c_str != "0" and c_str != vid:
                orig_id = c_str
                break

        content_orig_type = aweme.get("content_original_type")
        is_unoriginal = aweme.get("is_unoriginal")
        if is_unoriginal is None:
            is_unoriginal = misc.get("is_unoriginal")

        return {
            "video_id": vid,
            "title": str(aweme.get("desc") or ""),
            "author_username": uname,
            "video_url": f"https://www.tiktok.com/@{uname}/video/{vid}" if uname and vid else f"https://www.tiktok.com/video/{vid}",
            "geo": str(aweme.get("region") or author.get("region") or "").upper(),
            "device": device,
            "play_count": safe_int(stats.get("play_count")),
            "like_count": safe_int(stats.get("digg_count")),
            "comment_count": safe_int(stats.get("comment_count")),
            "share_count": safe_int(stats.get("share_count")),
            "create_time": safe_int(aweme.get("create_time")),
            "duration": safe_int(video_obj.get("duration")),
            "music_id": str(music.get("id") or ""),
            "music_original": music.get("is_original"),
            "original_item_id": orig_id,
            "content_original_type": content_orig_type,
            "is_unoriginal": is_unoriginal,
            "is_prohibited": bool(status.get("is_prohibited") or aweme.get("is_prohibited")),
            "in_reviewing": bool(status.get("in_reviewing") or aweme.get("in_reviewing")),
            "reviewed": status.get("reviewed"),
            "not_eligible": bool(status.get("not_eligible")),
            "private_status": safe_int(status.get("private_status")),
            "allow_share": status.get("allow_share", item_control.get("can_share")),
            "source": "tiktok_app_api",
            "has_deep_flags": True,
        }

    @staticmethod
    def _detect_device_from_web_item(item: Dict[str, Any], video_obj: Dict[str, Any]) -> str:
        blob = " ".join(
            str(x or "")
            for x in (
                item.get("backendSourceEventTracking"),
                video_obj.get("encodeUserTag"),
                video_obj.get("encodedType"),
            )
        ).lower()
        if any(k in blob for k in ("web", "pc", "desktop", "browser", "webapp")):
            return "Web / PC"
        if any(k in blob for k in ("ios", "iphone", "ipad")):
            return "Điện thoại (iOS)"
        if any(k in blob for k in ("android", "mobile")):
            return "Điện thoại (Android)"
        # Check bitrateInfo VideoExtra for mobile/web upload markers
        bitrate_info = video_obj.get("bitrateInfo")
        if isinstance(bitrate_info, list):
            for br in bitrate_info:
                if isinstance(br, dict):
                    extra = str(br.get("VideoExtra") or "").lower()
                    if "webapp" in extra or "web_upload" in extra:
                        return "Web / PC"
        # Standard vertical mobile video uploaded via TikTok app
        if video_obj.get("encodedType") == "normal":
            return "Điện thoại"
        return "Không rõ"

    @staticmethod
    def _detect_device(
        aweme: Dict[str, Any], misc: Dict[str, Any], source_info: Dict[str, Any]
    ) -> str:
        raw_blob = " ".join(
            str(x or "")
            for x in (
                source_info.get("platform"),
                source_info.get("source_type"),
                aweme.get("created_device"),
                aweme.get("client_device"),
                misc.get("creation_tool"),
                misc.get("upload_source"),
                misc.get("device_platform"),
                misc.get("client_device"),
                misc.get("shoot_way"),
                misc.get("upload_client"),
            )
        ).lower()

        if any(k in raw_blob for k in ("web", "pc", "desktop", "browser", "tiktok_webapp")):
            return "Web / PC"
        if any(k in raw_blob for k in ("ios", "iphone", "ipad")):
            return "Điện thoại (iOS)"
        if any(k in raw_blob for k in ("android", "musical_ly", "direct_shoot", "mobile", "camera", "capcut")):
            return "Điện thoại"
        if misc.get("is_web") is True:
            return "Web / PC"
        if aweme.get("aweme_type") is not None or aweme.get("video_control"):
            return "Điện thoại"
        return "Không rõ"

    @staticmethod
    def _merge_video_dicts(base: Dict[str, Any], extra: Dict[str, Any]) -> Dict[str, Any]:
        merged = dict(base)
        for k, v in extra.items():
            if v is None or v == "" or v == "Không rõ":
                if k not in merged:
                    merged[k] = v
                continue
            if k in ("play_count", "like_count", "comment_count", "share_count"):
                merged[k] = max(safe_int(merged.get(k)), safe_int(v))
            else:
                merged[k] = v
        if base.get("has_deep_flags") or extra.get("has_deep_flags"):
            merged["has_deep_flags"] = True
        return merged

    # ------------------------------------------------------------------
    # Analysis: Duplicate + Shadowban
    # ------------------------------------------------------------------
    @staticmethod
    def _build_video_result(index: int, raw_item: Dict[str, Any]) -> VideoCheckResult:
        vid = str(raw_item.get("video_id") or "")
        uname = str(raw_item.get("author_username") or "")
        video_url = str(
            raw_item.get("video_url")
            or (f"https://www.tiktok.com/@{uname}/video/{vid}" if uname and vid else f"https://www.tiktok.com/video/{vid}")
        )

        # Duplicate analysis
        orig_id = str(raw_item.get("original_item_id") or raw_item.get("duet_from_item_id") or "").strip()
        if orig_id in ("0", vid):
            orig_id = ""

        dup_status = "original"
        dup_reason = ""
        orig_url = f"https://www.tiktok.com/video/{orig_id}" if orig_id else ""

        if orig_id:
            dup_status = "duplicate"
            dup_reason = f"Phát hiện video gốc ID {orig_id}"
        elif raw_item.get("is_unoriginal") is True:
            dup_status = "duplicate"
            dup_reason = "TikTok đánh dấu nội dung chưa nguyên bản (is_unoriginal)"
        elif raw_item.get("content_original_type") in (0, "0", "unoriginal", "repost"):
            dup_status = "duplicate"
            dup_reason = "Phân loại content_original_type = trùng / reup"

        # Shadowban / Moderation analysis
        sb_status = "no"
        sb_reason = ""
        now = int(time.time())
        create_ts = safe_int(raw_item.get("create_time"))
        age_sec = (now - create_ts) if create_ts > 0 else 0
        plays = safe_int(raw_item.get("play_count"))

        if raw_item.get("is_prohibited") is True or safe_int(raw_item.get("take_down")) != 0:
            sb_status = "yes"
            sb_reason = "Vi phạm / Bị cấm hiển thị"
        elif raw_item.get("in_reviewing") is True or raw_item.get("reviewed") == 0:
            sb_status = "yes"
            sb_reason = "Đang xét duyệt / Hạn chế FYP"
        elif raw_item.get("index_enabled") is False:
            sb_status = "yes"
            sb_reason = "Bị tắt lập chỉ mục tìm kiếm / FYP (indexEnabled=False)"
        elif raw_item.get("not_eligible") is True or raw_item.get("is_classified") is True:
            sb_status = "yes"
            sb_reason = "Không đủ điều kiện đề xuất FYP"
        elif str(raw_item.get("display_penalty_type") or "0") != "0" or safe_int(raw_item.get("display_policy")) != 0:
            sb_status = "yes"
            sb_reason = "Có cờ phạt hiển thị từ hệ thống kiểm duyệt (penaltyContext)"
        elif raw_item.get("allow_share") is False or raw_item.get("share_enabled") is False:
            sb_status = "yes"
            sb_reason = "Bị tắt chia sẻ / Hạn chế phân phối"
        elif safe_int(raw_item.get("private_status")) != 0 or raw_item.get("private_item") is True:
            sb_status = "private"
            sb_reason = "Video riêng tư"
        elif age_sec >= 6 * 3600 and plays < 100:
            sb_status = "suspect"
            sb_reason = f"Đăng >6h nhưng chỉ {plays} view"

        device = str(raw_item.get("device") or "").strip() or "Không rõ"

        return VideoCheckResult(
            index=index,
            video_id=vid,
            title=str(raw_item.get("title") or "").strip() or f"Video #{vid}",
            video_url=video_url,
            author_username=uname,
            duplicate_status=dup_status,
            duplicate_reason=dup_reason,
            original_video_id=orig_id,
            original_video_url=orig_url,
            shadowban_status=sb_status,
            shadowban_reason=sb_reason,
            geo=str(raw_item.get("geo") or "").upper(),
            device=device,
            play_count=plays,
            like_count=safe_int(raw_item.get("like_count")),
            comment_count=safe_int(raw_item.get("comment_count")),
            share_count=safe_int(raw_item.get("share_count")),
            create_time=create_ts,
            source=str(raw_item.get("source") or ""),
        )

    @staticmethod
    def _apply_batch_duplicate_check(
        results: List[VideoCheckResult], raw_items: List[Dict[str, Any]]
    ) -> None:
        """Detect re-uploads within the same channel batch via FileHash or caption+duration."""
        indexed = list(zip(results, raw_items))
        indexed.sort(key=lambda pair: pair[0].create_time or 0)
        seen_hashes: Dict[str, VideoCheckResult] = {}
        seen_signatures: Dict[Tuple[str, int], VideoCheckResult] = {}

        for res, raw in indexed:
            fhash = str(raw.get("file_hash") or "").strip()
            if fhash:
                if fhash in seen_hashes:
                    earlier = seen_hashes[fhash]
                    if earlier.video_id != res.video_id and res.duplicate_status != "duplicate":
                        res.duplicate_status = "duplicate"
                        res.duplicate_reason = "Trùng mã FileHash với video đã đăng trước trên kênh"
                        res.original_video_id = earlier.video_id
                        res.original_video_url = earlier.video_url
                else:
                    seen_hashes[fhash] = res

            norm_title = normalize_title_for_match(res.title)
            duration = safe_int(raw.get("duration"))
            if len(norm_title) >= 12 and duration > 0:
                sig = (norm_title, duration)
                if sig in seen_signatures:
                    earlier = seen_signatures[sig]
                    if earlier.video_id != res.video_id and res.duplicate_status != "duplicate":
                        res.duplicate_status = "duplicate"
                        res.duplicate_reason = "Trùng nội dung & thời lượng với video đăng trước trên kênh"
                        res.original_video_id = earlier.video_id
                        res.original_video_url = earlier.video_url
                else:
                    seen_signatures[sig] = res
