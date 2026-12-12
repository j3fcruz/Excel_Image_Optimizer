"""Design tokens (pure Python, no Qt): palettes, spacing, radii, type scale, sizes."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    name: str
    bg: str
    surface: str
    surface_alt: str
    border: str
    border_strong: str
    text: str
    text_muted: str
    accent: str            # fills (primary buttons, progress)
    accent_hover: str
    accent_pressed: str
    accent_text: str       # accent used as TEXT/ICON colour on surfaces
    on_accent: str
    accent_soft: str
    focus: str
    sidebar_bg: str
    sidebar_text: str
    sidebar_text_active: str
    sidebar_active_bg: str
    sidebar_hover_bg: str
    success: str
    success_bg: str
    warning: str
    warning_bg: str
    danger: str
    danger_bg: str
    input_bg: str
    disabled_bg: str
    disabled_text: str
    table_alt: str
    toast_bg: str
    toast_text: str


LIGHT = Palette(
    name="light", bg="#F3F6FA", surface="#FFFFFF", surface_alt="#EAF0F7", border="#D3DCE8", border_strong="#7A8FAB",
    text="#14233A", text_muted="#4A5D78", accent="#1A5FAF", accent_hover="#154E93", accent_pressed="#103F78",
    accent_text="#1A5FAF", on_accent="#FFFFFF", accent_soft="#E3EEFB", focus="#0B7BFF",
    sidebar_bg="#0B2240", sidebar_text="#B9C8DC", sidebar_text_active="#FFFFFF", sidebar_active_bg="#1C3F6B", sidebar_hover_bg="#132F52",
    success="#17692F", success_bg="#E4F4E9", warning="#7A4F00", warning_bg="#FFF3D6", danger="#B3261E", danger_bg="#FBE7E5",
    input_bg="#FFFFFF", disabled_bg="#E3E9F1", disabled_text="#5F7089", table_alt="#F7F9FC", toast_bg="#0B2240", toast_text="#FFFFFF")

DARK = Palette(
    name="dark", bg="#0C1626", surface="#13223A", surface_alt="#1A2D4A", border="#2A4063", border_strong="#6F88AB",
    text="#E6EDF7", text_muted="#A3B4CC", accent="#2C6FBF", accent_hover="#2563B0", accent_pressed="#1D559A",
    accent_text="#7DB4F0", on_accent="#FFFFFF", accent_soft="#1A3358", focus="#7DB4F0",
    sidebar_bg="#08111F", sidebar_text="#A9BAD1", sidebar_text_active="#FFFFFF", sidebar_active_bg="#1C3F6B", sidebar_hover_bg="#0F2038",
    success="#6FD08C", success_bg="#173A27", warning="#F2C260", warning_bg="#3B2D0E", danger="#FF9A92", danger_bg="#4A1D1A",
    input_bg="#0F1C31", disabled_bg="#1B2A42", disabled_text="#8396B1", table_alt="#102038", toast_bg="#E6EDF7", toast_text="#0C1626")

PALETTES = {"light": LIGHT, "dark": DARK}

SPACING = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24, "xxl": 32}
RADII = {"sm": 4, "md": 6, "lg": 8}
FONT_FAMILY = '"Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif'
TYPE = {"caption": 11, "body": 13, "subtitle": 15, "title": 20, "display": 24}   # px
SIZES = {"button_h": 34, "input_h": 34, "icon_sm": 16, "icon_md": 20, "icon_lg": 24,
         "sidebar_w": 232, "sidebar_collapsed_w": 64, "status_h": 34, "content_max_w": 1080}


def _lin(c: int) -> float:
    v = c / 255
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def required_pairs(p: Palette) -> list[tuple[str, str, str, float]]:
    """(label, foreground, background, minimum ratio) - WCAG AA: 4.5 text, 3.0 UI components."""
    return [
        ("text on bg", p.text, p.bg, 4.5), ("text on surface", p.text, p.surface, 4.5), ("text on surface_alt", p.text, p.surface_alt, 4.5),
        ("muted on surface", p.text_muted, p.surface, 4.5), ("muted on bg", p.text_muted, p.bg, 4.5),
        ("on_accent on accent", p.on_accent, p.accent, 4.5), ("on_accent on accent_hover", p.on_accent, p.accent_hover, 4.5),
        ("on_accent on accent_pressed", p.on_accent, p.accent_pressed, 4.5),
        ("accent_text on surface", p.accent_text, p.surface, 4.5), ("accent_text on accent_soft", p.accent_text, p.accent_soft, 4.5),
        ("sidebar_text on sidebar", p.sidebar_text, p.sidebar_bg, 4.5), ("sidebar_active on active_bg", p.sidebar_text_active, p.sidebar_active_bg, 4.5),
        ("sidebar_text on hover", p.sidebar_text, p.sidebar_hover_bg, 4.5),
        ("success on its bg", p.success, p.success_bg, 4.5), ("warning on its bg", p.warning, p.warning_bg, 4.5),
        ("danger on its bg", p.danger, p.danger_bg, 4.5), ("toast text", p.toast_text, p.toast_bg, 4.5),
        ("text on input", p.text, p.input_bg, 4.5), ("disabled text on disabled bg", p.disabled_text, p.disabled_bg, 3.0),
        ("input border vs input bg", p.border_strong, p.input_bg, 3.0), ("focus ring vs surface", p.focus, p.surface, 3.0),
        ("focus ring vs bg", p.focus, p.bg, 3.0),
    ]
