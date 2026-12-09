# -*- coding: utf-8 -*-
"""Dark navy theme stylesheet matching the [K2D CHECK] reference UI."""

COLORS = {
    "bg_root": "#0A0F1E",
    "bg_card": "#11182D",
    "bg_card_inner": "#0D1325",
    "bg_result": "#131C33",
    "bg_input": "#141D32",
    "border": "#223054",
    "border_subtle": "#1B2645",
    "border_focus": "#3B82F6",
    "tab_bg": "#0D1426",
    "tab_active": "#273352",
    "text_primary": "#F8FAFC",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "tree_branch": "#475982",
    "green": "#22C55E",
    "green_bg": "#123524",
    "red": "#EF4444",
    "red_bg": "#3A161E",
    "amber": "#F59E0B",
    "amber_bg": "#3A2810",
    "cyan": "#38BDF8",
    "cta_bg": "#FFFFFF",
    "cta_hover": "#E8EEFF",
    "cta_text": "#0B1020",
}

STYLESHEET = f"""
QMainWindow, QDialog {{
    background-color: {COLORS["bg_root"]};
    color: {COLORS["text_primary"]};
    font-family: "Segoe UI", "Inter", Arial, sans-serif;
    font-size: 13px;
}}

QWidget {{
    color: {COLORS["text_primary"]};
    font-family: "Segoe UI", "Inter", Arial, sans-serif;
}}

QFrame#MainCard {{
    background-color: {COLORS["bg_card"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 18px;
}}

QFrame#SegmentedBar {{
    background-color: {COLORS["tab_bg"]};
    border: 1px solid {COLORS["border_subtle"]};
    border-radius: 12px;
}}

QPushButton#SegTab {{
    background-color: transparent;
    color: {COLORS["text_secondary"]};
    border: none;
    border-radius: 9px;
    padding: 9px 14px;
    font-size: 13px;
    font-weight: 600;
}}

QPushButton#SegTab:hover {{
    color: {COLORS["text_primary"]};
    background-color: #18233F;
}}

QPushButton#SegTab[active="true"] {{
    background-color: {COLORS["tab_active"]};
    color: {COLORS["text_primary"]};
}}

QLabel#BrandBadge {{
    background-color: #172342;
    color: #E2E8F0;
    border: 1px solid #2A3D6B;
    border-radius: 8px;
    padding: 4px 10px;
    font-weight: 700;
    font-size: 13px;
    letter-spacing: 0.5px;
}}

QLabel#VersionTag {{
    color: {COLORS["text_muted"]};
    font-size: 12px;
}}

QLabel#TabTitle {{
    color: {COLORS["text_primary"]};
    font-size: 24px;
    font-weight: 700;
}}

QLabel#TabSubtitle {{
    color: {COLORS["text_secondary"]};
    font-size: 13px;
}}

QLabel#HelperLabel {{
    color: {COLORS["text_muted"]};
    font-size: 12px;
}}

QLabel#ProgressLabel {{
    color: {COLORS["text_secondary"]};
    font-size: 12.5px;
    font-weight: 500;
}}

QPlainTextEdit#TargetInput, QLineEdit, QSpinBox {{
    background-color: {COLORS["bg_input"]};
    color: {COLORS["text_primary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 12px;
    padding: 10px 12px;
    font-size: 13.5px;
    selection-background-color: #2563EB;
}}

QPlainTextEdit#TargetInput:focus, QLineEdit:focus, QSpinBox:focus {{
    border: 1px solid {COLORS["border_focus"]};
}}

QSpinBox {{
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 12.5px;
}}

QPushButton#PrimaryButton {{
    background-color: {COLORS["cta_bg"]};
    color: {COLORS["cta_text"]};
    border: none;
    border-radius: 12px;
    padding: 12px 20px;
    font-size: 14.5px;
    font-weight: 700;
}}

QPushButton#PrimaryButton:hover {{
    background-color: {COLORS["cta_hover"]};
}}

QPushButton#PrimaryButton:pressed {{
    background-color: #D6E1FF;
}}

QPushButton#PrimaryButton:disabled {{
    background-color: #334155;
    color: #94A3B8;
}}

QPushButton#StopButton {{
    background-color: {COLORS["red_bg"]};
    color: #FCA5A5;
    border: 1px solid #7F1D1D;
    border-radius: 12px;
    padding: 12px 18px;
    font-size: 13.5px;
    font-weight: 700;
}}

QPushButton#StopButton:hover {{
    background-color: #4C1D24;
    color: #FFFFFF;
}}

QPushButton#TopToolBtn {{
    background-color: #141D35;
    color: #CBD5E1;
    border: 1px solid #24335A;
    border-radius: 8px;
    padding: 6px 11px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#TopToolBtn:hover {{
    background-color: #1D294A;
    color: #FFFFFF;
    border-color: #344B82;
}}

QPushButton#CopySmallBtn {{
    background-color: #1A2542;
    color: #CBD5E1;
    border: 1px solid #2B3B66;
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 11.5px;
    font-weight: 600;
}}

QPushButton#CopySmallBtn:hover {{
    background-color: #25345C;
    color: #FFFFFF;
}}

QProgressBar#ThinProgress {{
    background-color: #16203B;
    border: none;
    border-radius: 3px;
    max-height: 5px;
    min-height: 5px;
}}

QProgressBar#ThinProgress::chunk {{
    background-color: #38BDF8;
    border-radius: 3px;
}}

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QWidget#ResultsContainer {{
    background-color: transparent;
}}

QScrollBar:vertical {{
    background: #0D1426;
    width: 8px;
    margin: 2px 0;
    border-radius: 4px;
}}

QScrollBar::handle:vertical {{
    background: #273558;
    min-height: 28px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover {{
    background: #3B4F80;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QFrame#ResultCard {{
    background-color: {COLORS["bg_result"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 13px;
}}

QFrame#TreeBox {{
    background-color: {COLORS["bg_card_inner"]};
    border: 1px solid {COLORS["border_subtle"]};
    border-radius: 10px;
}}

QFrame#NoteBanner {{
    background-color: #261D0D;
    border: 1px solid #5C4214;
    border-radius: 8px;
}}

QFrame#ErrorBanner {{
    background-color: #2A1218;
    border: 1px solid #6E2030;
    border-radius: 8px;
}}

QFrame#Divider {{
    background-color: {COLORS["border_subtle"]};
    max-height: 1px;
    min-height: 1px;
}}

QLabel#CardHandle {{
    color: {COLORS["text_primary"]};
    font-size: 15px;
    font-weight: 700;
}}

QLabel#SummaryLabel {{
    color: {COLORS["text_secondary"]};
    font-size: 12px;
    font-weight: 500;
}}

QLabel#EmptyHint {{
    color: {COLORS["text_muted"]};
    font-size: 13px;
    padding: 28px 16px;
}}
"""
