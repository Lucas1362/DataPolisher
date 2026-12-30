"""Sistema de temas (Modo Claro e Modo Escuro) usando formato de cor nativo do Flet.

Importante: no Flet/Flutter, transparência deve usar `ft.Colors.with_opacity(alpha, '#RRGGBB')`
(e nunca hex CSS `#RRGGBBAA`, que no Flutter é interpretado como `#AARRGGBB`).
"""

from typing import Dict

import flet as ft

LIGHT_THEME: Dict[str, str] = {
    # Fundo claro neutro e frio (estilo Apple / Linear Light)
    "BG_APP": "#F4F5F7",
    "BG_GRADIENT_START": "#F8F9FB",
    "BG_GRADIENT_MID": "#F2F4F7",
    "BG_GRADIENT_END": "#ECEFF4",
    # Orbs frios ultra sutis atrás da sidebar de vidro
    "GLASS_ORB_1": ft.Colors.with_opacity(0.16, "#94A3B8"),
    "GLASS_ORB_2": ft.Colors.with_opacity(0.10, "#6366F1"),
    "GLASS_BG": ft.Colors.with_opacity(0.84, "#FFFFFF"),
    "GLASS_BORDER": ft.Colors.with_opacity(0.90, "#CBD5E1"),
    "TOPBAR_BG": ft.Colors.with_opacity(0.92, "#FFFFFF"),
    # Superfícies e campos
    "BG_SURFACE": "#FFFFFF",
    "BG_SUBTLE": "#F1F5F9",
    "BG_ZEBRA": "#F8FAFC",
    "INPUT_BG": "#FFFFFF",
    "BORDER": "#E2E8F0",
    "BORDER_STRONG": "#CBD5E1",
    # Tipografia nítida
    "TEXT_PRIMARY": "#0F172A",
    "TEXT_SECONDARY": "#475569",
    "TEXT_MUTED": "#64748B",
    "TEXT_ON_ACCENT": "#FFFFFF",
    # Acento único sóbrio (Índigo profissional) + CTA Grafite
    "ACCENT_PRIMARY": "#4F46E5",
    "ACCENT_PRIMARY_HOVER": "#4338CA",
    "ACCENT_SOFT": "#EEF2FF",
    "ACCENT_CTA": "#0F172A",
    "ACCENT_CTA_HOVER": "#1E293B",
    "TEXT_ON_CTA": "#FFFFFF",
    # Semântica discreta e legível
    "SUCCESS_BG": "#ECFDF5",
    "SUCCESS_TEXT": "#047857",
    "WARNING_BG": "#FEF3C7",
    "WARNING_TEXT": "#92400E",
    "SNACK_BG": "#0F172A",
    "SNACK_TEXT": "#FFFFFF",
    "SHADOW": ft.Colors.with_opacity(0.06, "#0F172A"),
    "GRIP": "#CBD5E1",
}

DARK_THEME: Dict[str, str] = {
    # Fundo escuro grafite real (estilo GitHub / Linear Dark)
    "BG_APP": "#0D1117",
    "BG_GRADIENT_START": "#0D1117",
    "BG_GRADIENT_MID": "#111622",
    "BG_GRADIENT_END": "#0F131C",
    # Orbs sutis atrás do vidro escuro
    "GLASS_ORB_1": ft.Colors.with_opacity(0.16, "#6366F1"),
    "GLASS_ORB_2": ft.Colors.with_opacity(0.10, "#38BDF8"),
    "GLASS_BG": ft.Colors.with_opacity(0.84, "#161B22"),
    "GLASS_BORDER": ft.Colors.with_opacity(0.14, "#F0F6FC"),
    "TOPBAR_BG": ft.Colors.with_opacity(0.92, "#161B22"),
    # Superfícies e campos de alto contraste
    "BG_SURFACE": "#161B22",
    "BG_SUBTLE": "#21262D",
    "BG_ZEBRA": "#1B212A",
    "INPUT_BG": "#0D1117",
    "BORDER": "#30363D",
    "BORDER_STRONG": "#484F58",
    # Tipografia clara com ótimo contraste
    "TEXT_PRIMARY": "#F0F6FC",
    "TEXT_SECONDARY": "#B1BAC4",
    "TEXT_MUTED": "#8B949E",
    "TEXT_ON_ACCENT": "#FFFFFF",
    # Acento luminoso suave no escuro + CTA claro elegante
    "ACCENT_PRIMARY": "#818CF8",
    "ACCENT_PRIMARY_HOVER": "#6366F1",
    "ACCENT_SOFT": ft.Colors.with_opacity(0.20, "#6366F1"),
    "ACCENT_CTA": "#F0F6FC",
    "ACCENT_CTA_HOVER": "#D0D7DE",
    "TEXT_ON_CTA": "#0D1117",
    # Semântica legível no escuro
    "SUCCESS_BG": ft.Colors.with_opacity(0.18, "#34D399"),
    "SUCCESS_TEXT": "#34D399",
    "WARNING_BG": ft.Colors.with_opacity(0.18, "#FBBF24"),
    "WARNING_TEXT": "#FCD34D",
    "SNACK_BG": "#F0F6FC",
    "SNACK_TEXT": "#0D1117",
    "SHADOW": ft.Colors.with_opacity(0.32, "#000000"),
    "GRIP": "#484F58",
}


def get_theme(dark_mode: bool = False) -> Dict[str, str]:
    """Retorna o dicionário de tokens do tema escolhido."""
    return DARK_THEME if dark_mode else LIGHT_THEME


# Tokens padrão (modo claro) para compatibilidade direta
BG_APP = LIGHT_THEME["BG_APP"]
BG_SURFACE = LIGHT_THEME["BG_SURFACE"]
BG_SUBTLE = LIGHT_THEME["BG_SUBTLE"]
BG_ZEBRA = LIGHT_THEME["BG_ZEBRA"]
BORDER = LIGHT_THEME["BORDER"]
BORDER_STRONG = LIGHT_THEME["BORDER_STRONG"]
TEXT_PRIMARY = LIGHT_THEME["TEXT_PRIMARY"]
TEXT_SECONDARY = LIGHT_THEME["TEXT_SECONDARY"]
TEXT_MUTED = LIGHT_THEME["TEXT_MUTED"]
TEXT_ON_ACCENT = LIGHT_THEME["TEXT_ON_ACCENT"]
ACCENT_PRIMARY = LIGHT_THEME["ACCENT_PRIMARY"]
ACCENT_PRIMARY_HOVER = LIGHT_THEME["ACCENT_PRIMARY_HOVER"]
ACCENT_SOFT = LIGHT_THEME["ACCENT_SOFT"]
ACCENT_CTA = LIGHT_THEME["ACCENT_CTA"]
ACCENT_CTA_HOVER = LIGHT_THEME["ACCENT_CTA_HOVER"]
SUCCESS_BG = LIGHT_THEME["SUCCESS_BG"]
SUCCESS_TEXT = LIGHT_THEME["SUCCESS_TEXT"]
WARNING_BG = LIGHT_THEME["WARNING_BG"]
WARNING_TEXT = LIGHT_THEME["WARNING_TEXT"]
SHADOW = LIGHT_THEME["SHADOW"]
