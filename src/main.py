import sys
from pathlib import Path

import flet as ft

from interface import DataCleanerApp
import paleta


def caminho_recurso(nome: str) -> Path:
    """Localiza recursos tanto no código-fonte quanto no executável empacotado."""
    if getattr(sys, "frozen", False):
        diretorio_base = Path(getattr(sys, "_MEIPASS", Path.cwd()))
    else:
        diretorio_base = Path(__file__).resolve().parent.parent
    return diretorio_base / "assets" / nome


def main(page: ft.Page):
    page.title = "DataPolisher Studio"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=paleta.LIGHT_THEME["ACCENT_PRIMARY"])
    page.dark_theme = ft.Theme(color_scheme_seed=paleta.DARK_THEME["ACCENT_PRIMARY"])
    page.window.width = 1280
    page.window.height = 760
    page.window.min_width = 960
    page.window.min_height = 600
    page.padding = 0
    page.spacing = 0
    page.bgcolor = paleta.BG_APP

    caminho_arquivo = caminho_recurso("iconeData1.ico")
    if caminho_arquivo.exists():
        page.window.icon = str(caminho_arquivo)

    app = DataCleanerApp(page)
    page.add(app)


if __name__ == "__main__":
    ft.run(main)
