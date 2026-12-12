"""Stylesheet builder (pure Python): one palette in, one Qt stylesheet out."""
from __future__ import annotations

from ui.design_tokens import FONT_FAMILY, RADII, SIZES, TYPE, Palette

STATE_KINDS = {  # status text -> badge kind
    "Ready": "neutral", "Processing": "processing", "Completed": "success", "Completed with warnings": "warning",
    "Failed": "error", "Validation failed": "error", "Cancelled": "warning",
}


def build_stylesheet(p: Palette, assets: dict[str, str] | None = None) -> str:
    a = assets or {}
    check = f"image: url({a['check']});" if a.get("check") else ""
    chevron = f"image: url({a['chevron']});" if a.get("chevron") else ""
    r = RADII
    return f"""
* {{ font-family: {FONT_FAMILY}; font-size: {TYPE['body']}px; color: {p.text}; }}
QMainWindow, QDialog, QWidget#Root, QWidget#PageBody {{ background-color: {p.bg}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QToolTip {{ background-color: {p.toast_bg}; color: {p.toast_text}; border: 1px solid {p.border}; padding: 4px 6px; }}

/* ---- typography ---- */
QLabel {{ background: transparent; }}
QLabel[role="display"] {{ font-size: {TYPE['display']}px; font-weight: 700; color: {p.text}; }}
QLabel[role="title"] {{ font-size: {TYPE['title']}px; font-weight: 700; }}
QLabel[role="subtitle"] {{ font-size: {TYPE['subtitle']}px; font-weight: 600; }}
QLabel[role="muted"] {{ color: {p.text_muted}; }}
QLabel[role="caption"] {{ color: {p.text_muted}; font-size: {TYPE['caption']}px; }}
QLabel[role="value"] {{ font-size: {TYPE['title']}px; font-weight: 700; }}

/* ---- cards ---- */
QFrame[card="true"] {{ background-color: {p.surface}; border: 1px solid {p.border}; border-radius: {r['lg']}px; }}
QFrame[card="true"] QLabel {{ border: none; }}
QFrame[banner="info"] {{ background-color: {p.accent_soft}; border: 1px solid {p.border}; border-radius: {r['md']}px; }}
QFrame[banner="warning"] {{ background-color: {p.warning_bg}; border: 1px solid {p.warning}; border-radius: {r['md']}px; }}
QFrame[banner="info"] QLabel, QFrame[banner="warning"] QLabel {{ border: none; }}
QFrame#StatusBar {{ background-color: {p.surface}; border-top: 1px solid {p.border}; }}
QFrame#StatusBar QLabel {{ border: none; }}

/* ---- sidebar ---- */
QFrame#Sidebar {{ background-color: {p.sidebar_bg}; border: none; }}
QFrame#Sidebar QLabel {{ color: {p.sidebar_text_active}; background: transparent; }}
QFrame#Sidebar QLabel[role="caption"] {{ color: {p.sidebar_text}; }}
QPushButton[nav="true"] {{ background-color: transparent; color: {p.sidebar_text}; border: 2px solid transparent; border-radius: {r['md']}px;
    text-align: left; padding: 8px 12px; font-weight: 600; min-height: 20px; }}
QPushButton[nav="true"]:hover {{ background-color: {p.sidebar_hover_bg}; color: {p.sidebar_text_active}; }}
QPushButton[nav="true"]:checked {{ background-color: {p.sidebar_active_bg}; color: {p.sidebar_text_active}; }}
QPushButton[nav="true"]:focus {{ border: 2px solid {p.focus}; }}
QToolButton[nav="true"] {{ background-color: transparent; border: 2px solid transparent; border-radius: {r['md']}px; padding: 6px; }}
QToolButton[nav="true"]:hover {{ background-color: {p.sidebar_hover_bg}; }}
QToolButton[nav="true"]:focus {{ border: 2px solid {p.focus}; }}

/* ---- buttons (identical box model for every variant: no layout jumps on focus) ---- */
QPushButton[variant] {{ min-height: {SIZES['button_h'] - 4}px; padding: 0 16px; border-radius: {r['md']}px; border: 2px solid transparent; font-weight: 600; }}
QPushButton[variant="primary"] {{ background-color: {p.accent}; color: {p.on_accent}; }}
QPushButton[variant="primary"]:hover {{ background-color: {p.accent_hover}; }}
QPushButton[variant="primary"]:pressed {{ background-color: {p.accent_pressed}; }}
QPushButton[variant="secondary"] {{ background-color: {p.surface}; color: {p.accent_text}; border: 2px solid {p.border_strong}; }}
QPushButton[variant="secondary"]:hover {{ background-color: {p.accent_soft}; }}
QPushButton[variant="secondary"]:pressed {{ background-color: {p.surface_alt}; }}
QPushButton[variant="ghost"] {{ background-color: transparent; color: {p.accent_text}; }}
QPushButton[variant="ghost"]:hover {{ background-color: {p.accent_soft}; }}
QPushButton[variant="danger"] {{ background-color: {p.danger_bg}; color: {p.danger}; border: 2px solid {p.danger}; }}
QPushButton[variant="danger"]:hover {{ background-color: {p.surface_alt}; }}
QPushButton[variant]:focus, QToolButton[variant]:focus {{ border: 2px solid {p.focus}; }}
QPushButton[variant]:disabled, QToolButton[variant]:disabled {{ background-color: {p.disabled_bg}; color: {p.disabled_text}; border: 2px solid transparent; }}
QToolButton[variant="icon"] {{ background-color: transparent; border: 2px solid transparent; border-radius: {r['md']}px; padding: 4px; }}
QToolButton[variant="icon"]:hover {{ background-color: {p.accent_soft}; }}

/* ---- inputs ---- */
QLineEdit, QSpinBox, QComboBox {{ min-height: {SIZES['input_h'] - 8}px; padding: 2px 8px; background-color: {p.input_bg};
    border: 1px solid {p.border_strong}; border-radius: {r['md']}px; selection-background-color: {p.accent}; selection-color: {p.on_accent}; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border: 2px solid {p.focus}; padding: 1px 7px; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ background-color: {p.disabled_bg}; color: {p.disabled_text}; border-color: {p.border}; }}
QComboBox::drop-down {{ width: 24px; border: none; }}
QComboBox::down-arrow {{ {chevron} width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background-color: {p.surface}; border: 1px solid {p.border_strong}; selection-background-color: {p.accent}; selection-color: {p.on_accent}; }}
QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {p.border_strong}; border-radius: 3px; background-color: {p.input_bg}; }}
QCheckBox::indicator:checked {{ background-color: {p.accent}; border-color: {p.accent}; {check} }}
QCheckBox::indicator:focus, QRadioButton::indicator:focus {{ border: 2px solid {p.focus}; }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ background-color: {p.disabled_bg}; border-color: {p.border}; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {p.disabled_text}; }}
QRadioButton::indicator {{ width: 16px; height: 16px; border: 1px solid {p.border_strong}; border-radius: 9px; background-color: {p.input_bg}; }}
QRadioButton::indicator:checked {{ border: 5px solid {p.accent}; background-color: {p.on_accent}; }}

/* ---- progress ---- */
QProgressBar {{ border: 1px solid {p.border_strong}; border-radius: {r['sm']}px; background-color: {p.input_bg}; text-align: center; min-height: 16px; max-height: 16px; color: {p.text}; }}
QProgressBar::chunk {{ background-color: {p.accent}; border-radius: {r['sm']}px; }}

/* ---- tables & lists ---- */
QTableView, QListWidget, QPlainTextEdit {{ background-color: {p.surface}; alternate-background-color: {p.table_alt}; border: 1px solid {p.border};
    border-radius: {r['md']}px; gridline-color: {p.border}; selection-background-color: {p.accent}; selection-color: {p.on_accent}; }}
QTableView:focus, QListWidget:focus, QPlainTextEdit:focus {{ border: 2px solid {p.focus}; }}
QHeaderView::section {{ background-color: {p.surface_alt}; color: {p.text}; border: none; border-bottom: 1px solid {p.border}; padding: 6px 8px; font-weight: 600; }}
QTableView::item {{ padding: 4px 8px; }}
QPlainTextEdit {{ font-family: "Cascadia Mono", Consolas, "Courier New", monospace; font-size: 12px; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p.border_strong}; border-radius: 5px; min-height: 28px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {p.border_strong}; border-radius: 5px; min-width: 28px; margin: 2px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QMenu {{ background-color: {p.surface}; border: 1px solid {p.border}; }}
QMenu::item:selected {{ background-color: {p.accent}; color: {p.on_accent}; }}

/* ---- drop zone ---- */
QFrame#DropZone {{ background-color: {p.accent_soft}; border: 2px dashed {p.border_strong}; border-radius: {r['lg']}px; }}
QFrame#DropZone[dragActive="true"] {{ background-color: {p.surface_alt}; border: 2px solid {p.focus}; }}
QFrame#DropZone QLabel {{ border: none; }}

/* ---- status badges ---- */
QFrame[badge] {{ border-radius: {r['sm']}px; border: 1px solid transparent; }}
QFrame[badge="neutral"] {{ background-color: {p.surface_alt}; border-color: {p.border}; }}
QFrame[badge="processing"], QFrame[badge="info"] {{ background-color: {p.accent_soft}; border-color: {p.accent_text}; }}
QFrame[badge="success"] {{ background-color: {p.success_bg}; border-color: {p.success}; }}
QFrame[badge="warning"] {{ background-color: {p.warning_bg}; border-color: {p.warning}; }}
QFrame[badge="error"] {{ background-color: {p.danger_bg}; border-color: {p.danger}; }}
QLabel[badgeText="neutral"] {{ color: {p.text}; font-weight: 600; }}
QLabel[badgeText="processing"], QLabel[badgeText="info"] {{ color: {p.accent_text}; font-weight: 600; }}
QLabel[badgeText="success"] {{ color: {p.success}; font-weight: 600; }}
QLabel[badgeText="warning"] {{ color: {p.warning}; font-weight: 600; }}
QLabel[badgeText="error"] {{ color: {p.danger}; font-weight: 600; }}

/* ---- toast ---- */
QFrame#Toast {{ background-color: {p.toast_bg}; border-radius: {r['md']}px; }}
QFrame#Toast QLabel {{ color: {p.toast_text}; border: none; }}
"""
