"""Camada de visualização (Flet) do DataPolisher Studio.

Foco em desempenho fluido (60+ FPS), menu lateral responsivo focado na tabela
e separação clara entre estado (DataSession) e interface.
"""

import math
import os
import time
from typing import Callable, List, Optional

import flet as ft

try:
    import flet_dropzone as ftd
except ImportError:
    ftd = None

import data_io
import modals
import paleta
from state import DataSession

PAGE_SIZE_OPTIONS = [25, 50, 100, 250]
SIDEBAR_EXPANDED_DEFAULT = 228
SIDEBAR_COLLAPSED_WIDTH = 56
SIDEBAR_MIN_WIDTH = 188
SIDEBAR_MAX_WIDTH = 340
SIDEBAR_COLLAPSE_THRESHOLD = 136
SIDEBAR_EXPAND_THRESHOLD = 92
RESPONSIVE_COMPACT_BREAKPOINT = 1040
TARGET_FRAME_INTERVAL = 1 / 60


def _native_dropzone_enabled() -> bool:
    """Ativa flet_dropzone.Dropzone em builds compilados com `flet build` (ou flag explícita)."""
    if ftd is None:
        return False
    return bool(
        os.environ.get("SERIOUS_PYTHON_SITE_PACKAGES")
        or os.environ.get("DATAPOLISHER_ENABLE_DROPZONE") == "1"
    )


def _safe_update(control) -> None:
    try:
        control.update()
    except (AttributeError, RuntimeError):
        pass


class DataCleanerApp(ft.Stack):
    def __init__(
        self,
        page: ft.Page,
        session: Optional[DataSession] = None,
        open_file_dialog: Optional[Callable[[], str]] = None,
        save_file_dialog: Optional[Callable[[], str]] = None,
    ):
        super().__init__(expand=True)
        self.app_page = page
        self.session = session if session is not None else DataSession()
        self._open_file_dialog = open_file_dialog
        self._save_file_dialog = save_file_dialog

        # Seletor nativo do Flet (sem dependência de tkinter, 100% compatível com flet build)
        self.file_picker = ft.FilePicker()
        if hasattr(self.app_page, "services") and self.file_picker not in self.app_page.services:
            self.app_page.services.append(self.file_picker)

        # Estado visual e de modelagem (foco principal na tabela)
        self.is_dark_mode = False
        self.sidebar_collapsed = False
        self.sidebar_width = SIDEBAR_EXPANDED_DEFAULT
        self._sidebar_drag_width = float(SIDEBAR_EXPANDED_DEFAULT)
        self._user_pinned_sidebar = False
        self.compact_density = False

        # Modelagem da tabela (busca, ordenação, colunas visíveis, paginação e arraste)
        self.search_query = ""
        self.visible_columns: Optional[List[str]] = None
        self.sort_column: Optional[str] = None
        self.sort_ascending = True
        self.page_size = 50
        self.current_page = 0

        self.custom_table_width: Optional[float] = None
        self.custom_table_height: Optional[float] = None
        self._drag_last_update = 0.0

        self._build_layout()
        self._sync_ui(update_page=False)

        if hasattr(self.app_page, "on_resize"):
            self.app_page.on_resize = self._on_window_resize

    @property
    def theme(self):
        return paleta.get_theme(self.is_dark_mode)

    def _build_layout(self) -> None:
        t = self.theme

        # Controles enxutos da topbar (48px para maximizar área da tabela)
        self.file_badge_text = ft.Text(
            "Nenhum arquivo aberto",
            size=12,
            color=t["TEXT_SECONDARY"],
            weight=ft.FontWeight.W_500,
        )
        self.sidebar_toggle_btn = ft.IconButton(
            icon=ft.Icons.MENU_ROUNDED if self.sidebar_collapsed else ft.Icons.MENU_OPEN_ROUNDED,
            icon_size=19,
            icon_color=t["TEXT_PRIMARY"],
            tooltip="Expandir menu lateral" if self.sidebar_collapsed else "Recolher menu lateral",
            on_click=self.toggle_sidebar,
        )
        self.sidebar_inner_toggle_btn = ft.IconButton(
            icon=ft.Icons.CHEVRON_LEFT_ROUNDED,
            icon_size=17,
            icon_color=t["TEXT_SECONDARY"],
            tooltip="Recolher menu (mais espaço para a tabela)",
            on_click=self.toggle_sidebar,
        )
        self.theme_toggle_btn = ft.IconButton(
            icon=ft.Icons.LIGHT_MODE_OUTLINED if self.is_dark_mode else ft.Icons.DARK_MODE_OUTLINED,
            icon_size=19,
            icon_color=t["TEXT_PRIMARY"],
            tooltip="Alternar para modo claro" if self.is_dark_mode else "Alternar para modo escuro",
            on_click=self.toggle_theme,
        )
        self.open_button = ft.OutlinedButton(
            "Trocar arquivo",
            icon=ft.Icons.SWAP_HORIZ_ROUNDED,
            on_click=self.pick_file,
            visible=False,
            style=ft.ButtonStyle(
                color=t["TEXT_PRIMARY"],
                side=ft.BorderSide(1, t["BORDER_STRONG"]),
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            ),
        )
        self.undo_button = ft.OutlinedButton(
            "Desfazer",
            icon=ft.Icons.UNDO_ROUNDED,
            on_click=self.undo_action,
            disabled=True,
            style=ft.ButtonStyle(
                color={
                    ft.ControlState.DEFAULT: t["TEXT_PRIMARY"],
                    ft.ControlState.DISABLED: t["TEXT_MUTED"],
                },
                side={
                    ft.ControlState.DEFAULT: ft.BorderSide(1, t["BORDER_STRONG"]),
                    ft.ControlState.DISABLED: ft.BorderSide(1, t["BORDER"]),
                },
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            ),
        )
        self.save_button = ft.FilledButton(
            "Salvar",
            icon=ft.Icons.SAVE_OUTLINED,
            on_click=self.save_file,
            disabled=True,
            style=ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: t["ACCENT_CTA"],
                    ft.ControlState.HOVERED: t["ACCENT_CTA_HOVER"],
                    ft.ControlState.DISABLED: t["BG_SUBTLE"],
                },
                color={
                    ft.ControlState.DEFAULT: t["TEXT_ON_CTA"],
                    ft.ControlState.DISABLED: t["TEXT_MUTED"],
                },
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.Padding.symmetric(horizontal=14, vertical=8),
            ),
        )

        # Métricas da faixa horizontal compacta (sempre visíveis)
        self.metric_rows_text = ft.Text("—", size=12, weight=ft.FontWeight.W_600, color=t["TEXT_PRIMARY"])
        self.metric_cols_text = ft.Text("—", size=12, weight=ft.FontWeight.W_600, color=t["TEXT_PRIMARY"])
        self.metric_nulls_text = ft.Text("—", size=12, weight=ft.FontWeight.W_600, color=t["TEXT_PRIMARY"])
        self.metric_dups_text = ft.Text("—", size=12, weight=ft.FontWeight.W_600, color=t["TEXT_PRIMARY"])
        self.metric_std_text = ft.Text("—", size=12, weight=ft.FontWeight.W_600, color=t["TEXT_PRIMARY"])

        self.std_issues_badge = self._make_count_badge()
        self.dups_badge = self._make_count_badge()
        self.nulls_badge = self._make_count_badge()

        # Pontos de alerta no trilho compacto (rail)
        self.rail_std_dot = self._make_alert_dot()
        self.rail_dups_dot = self._make_alert_dot()
        self.rail_nulls_dot = self._make_alert_dot()

        # Botões da sidebar (versão expandida — sem hover Python para 60+ FPS nativos)
        self.btn_check_names = self._build_sidebar_action(
            label="Verificar Nomes",
            icon=ft.Icons.SPELLCHECK_ROUNDED,
            on_click=self.open_standardization_check_dialog,
            badge=self.std_issues_badge,
            tooltip="Verificar erros de capitalização em nomes, cidades e estados",
        )
        self.btn_remove_duplicates = self._build_sidebar_action(
            label="Remover Duplicatas",
            icon=ft.Icons.DELETE_SWEEP_OUTLINED,
            on_click=self.remove_duplicates,
            badge=self.dups_badge,
            tooltip="Remover linhas duplicadas",
        )
        self.btn_fill_na = self._build_sidebar_action(
            label="Preencher Nulos",
            icon=ft.Icons.AUTO_FIX_HIGH_OUTLINED,
            on_click=self.open_fill_na_dialog,
            badge=self.nulls_badge,
            tooltip="Preencher valores ausentes preservando tipos",
        )
        self.btn_standardize = self._build_sidebar_action(
            label="Padronizar Textos",
            icon=ft.Icons.TEXT_FORMAT_ROUNDED,
            on_click=self.open_standardize_dialog,
            tooltip="Converter caixa e remover acentos",
        )
        self.btn_model_columns = self._build_sidebar_action(
            label="Modelar Colunas",
            icon=ft.Icons.VIEW_COLUMN_OUTLINED,
            on_click=self.open_columns_dialog,
            tooltip="Ocultar, reordenar ou remover colunas",
        )
        self.btn_rename = self._build_sidebar_action(
            label="Renomear Coluna",
            icon=ft.Icons.DRIVE_FILE_RENAME_OUTLINE,
            on_click=self.open_rename_dialog,
            tooltip="Renomear uma coluna da base",
        )

        # Ícones do rail compacto (com indicador discreto de pendências)
        self._rail_icon_buttons = [
            self._build_rail_icon_button(ft.Icons.SPELLCHECK_ROUNDED, "Verificar Nomes", self.open_standardization_check_dialog),
            self._build_rail_icon_button(ft.Icons.DELETE_SWEEP_OUTLINED, "Remover Duplicatas", self.remove_duplicates),
            self._build_rail_icon_button(ft.Icons.AUTO_FIX_HIGH_OUTLINED, "Preencher Nulos", self.open_fill_na_dialog),
            self._build_rail_icon_button(ft.Icons.TEXT_FORMAT_ROUNDED, "Padronizar Textos", self.open_standardize_dialog),
            self._build_rail_icon_button(ft.Icons.VIEW_COLUMN_OUTLINED, "Modelar Colunas", self.open_columns_dialog),
            self._build_rail_icon_button(ft.Icons.DRIVE_FILE_RENAME_OUTLINE, "Renomear Coluna", self.open_rename_dialog),
        ]
        self._rail_items = [
            self._wrap_rail_button(self._rail_icon_buttons[0], self.rail_std_dot),
            self._wrap_rail_button(self._rail_icon_buttons[1], self.rail_dups_dot),
            self._wrap_rail_button(self._rail_icon_buttons[2], self.rail_nulls_dot),
            self._rail_icon_buttons[3],
            ft.Divider(height=8, color=t["BORDER"]),
            self._rail_icon_buttons[4],
            self._rail_icon_buttons[5],
        ]

        self._data_action_buttons = [
            self.btn_check_names,
            self.btn_remove_duplicates,
            self.btn_fill_na,
            self.btn_standardize,
            self.btn_model_columns,
            self.btn_rename,
            *self._rail_icon_buttons,
        ]

        # Controles de modelagem integrados no cabeçalho do card da tabela
        self.search_field = ft.TextField(
            value=self.search_query,
            hint_text="Filtrar registros...",
            hint_style=ft.TextStyle(color=t["TEXT_MUTED"]),
            prefix_icon=ft.Icons.SEARCH_ROUNDED,
            dense=True,
            height=34,
            width=210,
            text_size=12,
            filled=True,
            fill_color=t["INPUT_BG"],
            border_radius=8,
            border_color=t["BORDER_STRONG"],
            focused_border_color=t["ACCENT_PRIMARY"],
            color=t["TEXT_PRIMARY"],
            content_padding=ft.Padding.symmetric(horizontal=10, vertical=5),
            on_change=self._on_search_change,
        )
        self.density_button = ft.OutlinedButton(
            "Compacta" if self.compact_density else "Confortável",
            icon=ft.Icons.DENSITY_SMALL_ROUNDED if self.compact_density else ft.Icons.DENSITY_MEDIUM_ROUNDED,
            on_click=self.toggle_density,
            style=ft.ButtonStyle(
                color=t["TEXT_PRIMARY"],
                side=ft.BorderSide(1, t["BORDER_STRONG"]),
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            ),
        )
        self.columns_toolbar_button = ft.OutlinedButton(
            "Colunas",
            icon=ft.Icons.VIEW_COLUMN_OUTLINED,
            on_click=self.open_columns_dialog,
            style=ft.ButtonStyle(
                color=t["TEXT_PRIMARY"],
                side=ft.BorderSide(1, t["BORDER_STRONG"]),
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            ),
        )
        self.reset_size_button = ft.TextButton(
            "Ajustar 100%",
            icon=ft.Icons.FIT_SCREEN_ROUNDED,
            visible=(self.custom_table_width is not None or self.custom_table_height is not None),
            on_click=self.reset_table_size,
            style=ft.ButtonStyle(
                color=t["ACCENT_PRIMARY"],
                padding=ft.Padding.symmetric(horizontal=8, vertical=6),
            ),
        )

        # Paginação e legenda
        self.preview_caption = ft.Text("", size=12, color=t["TEXT_SECONDARY"])
        self.page_size_dropdown = ft.Dropdown(
            options=[ft.dropdown.Option(str(size)) for size in PAGE_SIZE_OPTIONS],
            value=str(self.page_size),
            width=82,
            dense=True,
            text_size=12,
            filled=True,
            fill_color=t["INPUT_BG"],
            bgcolor=t["BG_SURFACE"],
            border_color=t["BORDER_STRONG"],
            focused_border_color=t["ACCENT_PRIMARY"],
            color=t["TEXT_PRIMARY"],
            on_select=self._on_page_size_change,
        )
        self.page_info_text = ft.Text("", size=12, color=t["TEXT_SECONDARY"])
        self.prev_page_button = ft.IconButton(
            icon=ft.Icons.CHEVRON_LEFT_ROUNDED,
            icon_size=18,
            icon_color=t["TEXT_PRIMARY"],
            disabled_color=t["TEXT_MUTED"],
            tooltip="Página anterior",
            on_click=self._go_prev_page,
            disabled=True,
        )
        self.next_page_button = ft.IconButton(
            icon=ft.Icons.CHEVRON_RIGHT_ROUNDED,
            icon_size=18,
            icon_color=t["TEXT_PRIMARY"],
            disabled_color=t["TEXT_MUTED"],
            tooltip="Próxima página",
            on_click=self._go_next_page,
            disabled=True,
        )

        # DataTable otimizada com build_rows_on_demand=True para rolagem a 60+ FPS
        self.data_table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text("Coluna", color=t["TEXT_PRIMARY"]))],
            rows=[],
            build_rows_on_demand=True,
            bgcolor=t["BG_SURFACE"],
            heading_row_color=t["BG_SUBTLE"],
            heading_text_style=ft.TextStyle(
                size=12,
                weight=ft.FontWeight.W_600,
                color=t["TEXT_PRIMARY"],
            ),
            sort_arrow_icon_color=t["ACCENT_PRIMARY"],
            heading_row_height=34 if self.compact_density else 38,
            data_row_min_height=26 if self.compact_density else 32,
            data_row_max_height=30 if self.compact_density else 36,
            horizontal_margin=12 if self.compact_density else 14,
            column_spacing=16 if self.compact_density else 22,
            divider_thickness=0.6,
            show_bottom_border=True,
        )

        # Faixa horizontal compacta de resumo SEMPRE visível + foco total na tabela
        self.summary_strip_view = self._build_horizontal_summary()
        self.empty_state_view = self._build_empty_state()
        self.table_card_view = self._build_table_card()
        self.table_card_view.visible = False
        self.loaded_workspace_view = self.table_card_view

        self.table_area_wrapper = ft.Container(
            content=ft.Column(
                controls=[
                    self.summary_strip_view,
                    ft.Stack(
                        controls=[self.empty_state_view, self.table_card_view],
                        expand=True,
                    ),
                ],
                spacing=8,
                expand=True,
            ),
            expand=True,
            padding=ft.Padding.only(left=6, right=12, top=10, bottom=10),
        )

        # Sidebar em Glassmorphism leve (único BackdropFilter da tela) + divisor 60 FPS
        self.sidebar_container = self._build_sidebar()
        self.sidebar_resizer = ft.GestureDetector(
            content=ft.Container(
                width=8,
                bgcolor="transparent",
                alignment=ft.Alignment.CENTER,
                tooltip="Arraste para redimensionar, recolher ou expandir o menu",
                content=ft.Container(
                    width=3,
                    height=36,
                    border_radius=4,
                    bgcolor=t["GRIP"],
                ),
            ),
            mouse_cursor=ft.MouseCursor.RESIZE_LEFT_RIGHT,
            drag_interval=8,
            on_pan_start=self._on_sidebar_drag_start,
            on_pan_update=self._on_sidebar_drag,
            on_pan_end=self._on_sidebar_drag_end,
        )

        # Barra de status discreta (28px)
        self.status_left_text = ft.Text(
            "Pronto · Aguardando arquivo",
            size=11,
            color=t["TEXT_SECONDARY"],
        )
        self.status_right_text = ft.Text(
            "Formatos suportados: CSV, XLSX, XLS, ODS, JSON",
            size=11,
            color=t["TEXT_MUTED"],
        )

        # Fundo ambiente sem Blur custoso (RadialGradient suave = 0 custo extra de GPU)
        background_layer = ft.Container(
            expand=True,
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_LEFT,
                end=ft.Alignment.BOTTOM_RIGHT,
                colors=[t["BG_GRADIENT_START"], t["BG_GRADIENT_MID"], t["BG_GRADIENT_END"]],
            ),
        )
        ambient_glow = ft.Stack(
            expand=True,
            controls=[
                ft.Container(
                    left=-80,
                    top=40,
                    width=300,
                    height=300,
                    border_radius=150,
                    gradient=ft.RadialGradient(
                        colors=[t["GLASS_ORB_1"], "transparent"],
                    ),
                ),
                ft.Container(
                    left=-20,
                    bottom=-60,
                    width=260,
                    height=260,
                    border_radius=130,
                    gradient=ft.RadialGradient(
                        colors=[t["GLASS_ORB_2"], "transparent"],
                    ),
                ),
            ],
        )

        foreground_layer = ft.Column(
            expand=True,
            spacing=0,
            controls=[
                self._build_topbar(),
                ft.Row(
                    controls=[
                        self.sidebar_container,
                        self.sidebar_resizer,
                        self.table_area_wrapper,
                    ],
                    expand=True,
                    spacing=0,
                    vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                ),
                self._build_statusbar(),
            ],
        )

        self.controls = [background_layer, ambient_glow, foreground_layer]

    def _make_count_badge(self) -> ft.Container:
        t = self.theme
        return ft.Container(
            content=ft.Text("0", size=11, weight=ft.FontWeight.W_600, color=t["WARNING_TEXT"]),
            bgcolor=t["WARNING_BG"],
            padding=ft.Padding.symmetric(horizontal=6, vertical=2),
            border_radius=10,
            visible=False,
        )

    def _make_alert_dot(self) -> ft.Container:
        return ft.Container(
            width=7,
            height=7,
            border_radius=4,
            bgcolor=self.theme["WARNING_TEXT"],
            right=6,
            top=6,
            visible=False,
        )

    def _wrap_rail_button(self, button: ft.IconButton, dot: ft.Container) -> ft.Stack:
        return ft.Stack(
            controls=[button, dot],
            width=40,
            height=40,
        )

    def _build_rail_icon_button(self, icon, tooltip: str, on_click) -> ft.IconButton:
        t = self.theme
        return ft.IconButton(
            icon=icon,
            icon_size=19,
            icon_color=t["TEXT_SECONDARY"],
            disabled_color=t["TEXT_MUTED"],
            tooltip=tooltip,
            on_click=on_click,
            disabled=True,
        )

    def _build_sidebar_action(
        self,
        label: str,
        icon,
        on_click,
        badge: Optional[ft.Container] = None,
        tooltip: Optional[str] = None,
    ) -> ft.Button:
        t = self.theme
        row_controls = [
            ft.Icon(icon, size=17),
            ft.Text(label, size=12, weight=ft.FontWeight.W_500, expand=True),
        ]
        if badge is not None:
            row_controls.append(badge)

        return ft.Button(
            content=ft.Row(
                controls=row_controls,
                spacing=9,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            on_click=on_click,
            disabled=True,
            elevation=0,
            tooltip=tooltip,
            style=ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: "transparent",
                    ft.ControlState.HOVERED: t["BG_SUBTLE"],
                    ft.ControlState.DISABLED: "transparent",
                },
                color={
                    ft.ControlState.DEFAULT: t["TEXT_PRIMARY"],
                    ft.ControlState.DISABLED: t["TEXT_MUTED"],
                },
                icon_color={
                    ft.ControlState.DEFAULT: t["TEXT_SECONDARY"],
                    ft.ControlState.HOVERED: t["ACCENT_PRIMARY"],
                    ft.ControlState.DISABLED: t["TEXT_MUTED"],
                },
                side={
                    ft.ControlState.DEFAULT: ft.BorderSide(1, "transparent"),
                    ft.ControlState.HOVERED: ft.BorderSide(1, t["BORDER"]),
                    ft.ControlState.DISABLED: ft.BorderSide(1, "transparent"),
                },
                shape=ft.RoundedRectangleBorder(radius=10),
                padding=ft.Padding.symmetric(horizontal=10, vertical=9),
            ),
        )

    def _build_topbar(self) -> ft.Container:
        t = self.theme
        brand = ft.Row(
            controls=[
                self.sidebar_toggle_btn,
                ft.Container(
                    content=ft.Icon(
                        ft.Icons.AUTO_AWESOME_ROUNDED,
                        size=16,
                        color=t["ACCENT_PRIMARY"],
                    ),
                    width=30,
                    height=30,
                    border_radius=8,
                    bgcolor=t["ACCENT_SOFT"],
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Row(
                    controls=[
                        ft.Text(
                            "DataPolisher",
                            size=15,
                            weight=ft.FontWeight.W_700,
                            color=t["TEXT_PRIMARY"],
                        ),
                        ft.Container(
                            content=ft.Text(
                                "Studio",
                                size=10,
                                weight=ft.FontWeight.W_600,
                                color=t["ACCENT_PRIMARY"],
                            ),
                            bgcolor=t["ACCENT_SOFT"],
                            padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                            border_radius=5,
                        ),
                    ],
                    spacing=5,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Container(
                    width=1,
                    height=18,
                    bgcolor=t["BORDER"],
                    margin=ft.Margin.symmetric(horizontal=6),
                ),
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Icon(
                                ft.Icons.INSERT_DRIVE_FILE_OUTLINED,
                                size=13,
                                color=t["TEXT_SECONDARY"],
                            ),
                            self.file_badge_text,
                        ],
                        spacing=5,
                        tight=True,
                    ),
                    bgcolor=t["BG_SUBTLE"],
                    padding=ft.Padding.symmetric(horizontal=9, vertical=4),
                    border_radius=7,
                ),
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        actions = ft.Row(
            controls=[self.theme_toggle_btn, self.open_button, self.undo_button, self.save_button],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        return ft.Container(
            content=ft.Row(
                controls=[brand, actions],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            height=48,
            bgcolor=t["BG_SURFACE"],
            padding=ft.Padding.symmetric(horizontal=12, vertical=0),
            border=ft.Border.only(bottom=ft.BorderSide(1, t["BORDER"])),
        )

    def _build_metric_tile(self, label: str, value_text: ft.Text) -> ft.Container:
        t = self.theme
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Text(label, size=11, color=t["TEXT_SECONDARY"]),
                    value_text,
                ],
                spacing=5,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=t["BG_SUBTLE"],
            border=ft.Border.all(1, t["BORDER"]),
            border_radius=7,
            padding=ft.Padding.symmetric(horizontal=9, vertical=4),
        )

    def _build_horizontal_summary(self) -> ft.Container:
        t = self.theme
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Text(
                        "RESUMO",
                        size=10,
                        weight=ft.FontWeight.W_600,
                        color=t["TEXT_MUTED"],
                    ),
                    self._build_metric_tile("Linhas", self.metric_rows_text),
                    self._build_metric_tile("Colunas", self.metric_cols_text),
                    self._build_metric_tile("Nulos", self.metric_nulls_text),
                    self._build_metric_tile("Duplicatas", self.metric_dups_text),
                    self._build_metric_tile("Padronização", self.metric_std_text),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                wrap=True,
            ),
            bgcolor=t["BG_SURFACE"],
            border=ft.Border.all(1, t["BORDER"]),
            border_radius=12,
            padding=ft.Padding.symmetric(horizontal=14, vertical=7),
        )

    def _build_section_label(self, text: str) -> ft.Text:
        return ft.Text(
            text,
            size=10,
            weight=ft.FontWeight.W_600,
            color=self.theme["TEXT_MUTED"],
        )

    def _build_sidebar(self) -> ft.Container:
        t = self.theme

        self.sidebar_expanded_content = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        self._build_section_label("LIMPEZA & CHECAGEM"),
                        self.sidebar_inner_toggle_btn,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self.btn_check_names,
                self.btn_remove_duplicates,
                self.btn_fill_na,
                self.btn_standardize,
                ft.Divider(height=12, color=t["BORDER"]),
                self._build_section_label("MODELAGEM & ESTRUTURA"),
                self.btn_model_columns,
                self.btn_rename,
            ],
            spacing=5,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            scroll=ft.ScrollMode.AUTO,
            visible=not self.sidebar_collapsed,
        )

        self.sidebar_collapsed_content = ft.Column(
            controls=[
                ft.IconButton(
                    icon=ft.Icons.CHEVRON_RIGHT_ROUNDED,
                    icon_size=18,
                    icon_color=t["TEXT_SECONDARY"],
                    tooltip="Expandir menu lateral",
                    on_click=self.toggle_sidebar,
                ),
                ft.Divider(height=6, color=t["BORDER"]),
                *self._rail_items,
            ],
            spacing=4,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            scroll=ft.ScrollMode.AUTO,
            visible=self.sidebar_collapsed,
        )

        return ft.Container(
            content=ft.Stack(
                controls=[self.sidebar_expanded_content, self.sidebar_collapsed_content],
                expand=True,
            ),
            width=SIDEBAR_COLLAPSED_WIDTH if self.sidebar_collapsed else self.sidebar_width,
            bgcolor=t["GLASS_BG"],
            blur=ft.Blur(10, 10),
            margin=ft.Margin.only(left=10, top=10, bottom=10),
            padding=6 if self.sidebar_collapsed else 12,
            border=ft.Border.all(1, t["GLASS_BORDER"]),
            border_radius=16,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            shadow=ft.BoxShadow(blur_radius=12, color=t["SHADOW"]),
            animate=ft.Animation(160, ft.AnimationCurve.DECELERATE),
        )

    def _on_dropzone_paste_files(self, e):
        files = getattr(e, "files", None) or []
        if not files:
            return
        first = files[0]
        self.load_file_bytes(getattr(first, "name", ""), getattr(first, "bytes", b""))

    def _on_dropzone_dropped(self, e):
        files = getattr(e, "files", None) or []
        if not files:
            return
        first = files[0]
        file_path = getattr(first, "path", "")
        if file_path:
            self.load_file_path(file_path)

    def _on_dropzone_entered(self, _):
        t = self.theme
        if hasattr(self, "drop_area_container"):
            self.drop_area_container.border = ft.Border.all(2, t["ACCENT_PRIMARY"])
            self.drop_area_container.bgcolor = t["ACCENT_SOFT"]
            _safe_update(self.drop_area_container)

    def _on_dropzone_exited(self, _):
        t = self.theme
        if hasattr(self, "drop_area_container"):
            self.drop_area_container.border = ft.Border.all(1.2, t["BORDER_STRONG"])
            self.drop_area_container.bgcolor = t["BG_SURFACE"]
            _safe_update(self.drop_area_container)

    def _on_dropzone_path_submit(self, e):
        raw_path = (e.control.value or "").strip().strip('"').strip("'")
        if raw_path:
            self.load_file_path(raw_path)

    def _build_empty_state(self) -> ft.Container:
        t = self.theme
        format_chips = ft.Row(
            controls=[
                ft.Container(
                    content=ft.Text(fmt, size=11, weight=ft.FontWeight.W_500, color=t["TEXT_SECONDARY"]),
                    bgcolor=t["BG_SUBTLE"],
                    border=ft.Border.all(1, t["BORDER"]),
                    padding=ft.Padding.symmetric(horizontal=9, vertical=3),
                    border_radius=6,
                )
                for fmt in ("CSV", "XLSX", "XLS", "ODS", "JSON")
            ],
            spacing=6,
            alignment=ft.MainAxisAlignment.CENTER,
        )

        self.dropzone_input = ft.TextField(
            hint_text="Ou cole o caminho do arquivo e pressione Enter",
            hint_style=ft.TextStyle(color=t["TEXT_MUTED"]),
            dense=True,
            text_size=12,
            width=400,
            text_align=ft.TextAlign.CENTER,
            filled=True,
            fill_color=t["INPUT_BG"],
            border_radius=8,
            border_color=t["BORDER_STRONG"],
            focused_border_color=t["ACCENT_PRIMARY"],
            color=t["TEXT_PRIMARY"],
            content_padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            on_paste_files=self._on_dropzone_paste_files,
            on_submit=self._on_dropzone_path_submit,
        )

        self.drop_area_container = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Container(
                        content=ft.Icon(
                            ft.Icons.UPLOAD_FILE_OUTLINED,
                            size=32,
                            color=t["TEXT_SECONDARY"],
                        ),
                        width=60,
                        height=60,
                        border_radius=15,
                        bgcolor=t["BG_SUBTLE"],
                        border=ft.Border.all(1, t["BORDER"]),
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Text(
                        "Clique aqui para carregar um arquivo",
                        size=17,
                        weight=ft.FontWeight.W_600,
                        color=t["TEXT_PRIMARY"],
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        "Selecione uma base de dados do seu computador para iniciar a higienização.",
                        size=12,
                        color=t["TEXT_SECONDARY"],
                        text_align=ft.TextAlign.CENTER,
                    ),
                    format_chips,
                    ft.Container(height=4),
                    self.dropzone_input,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10,
                tight=True,
            ),
            width=500,
            padding=ft.Padding.symmetric(horizontal=34, vertical=34),
            bgcolor=t["BG_SURFACE"],
            border=ft.Border.all(1.2, t["BORDER_STRONG"]),
            border_radius=14,
            shadow=ft.BoxShadow(blur_radius=12, color=t["SHADOW"]),
            ink=True,
            on_click=self.pick_file,
        )

        drop_target: ft.Control = self.drop_area_container
        if _native_dropzone_enabled():
            drop_target = ftd.Dropzone(
                content=self.drop_area_container,
                allowed_file_types=["csv", "xlsx", "xls", "ods", "json"],
                on_dropped=self._on_dropzone_dropped,
                on_entered=self._on_dropzone_entered,
                on_exited=self._on_dropzone_exited,
            )

        return ft.Container(
            content=drop_target,
            alignment=ft.Alignment.CENTER,
            expand=True,
        )

    def _build_table_card(self) -> ft.Container:
        t = self.theme
        table_header = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Icon(
                                ft.Icons.TABLE_CHART_OUTLINED,
                                size=15,
                                color=t["ACCENT_PRIMARY"],
                            ),
                            ft.Text(
                                "Tabela de Dados",
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=t["TEXT_PRIMARY"],
                            ),
                            self.preview_caption,
                        ],
                        spacing=7,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        controls=[
                            self.search_field,
                            self.density_button,
                            self.columns_toolbar_button,
                            self.reset_size_button,
                        ],
                        spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                wrap=True,
            ),
            padding=ft.Padding.symmetric(horizontal=12, vertical=7),
            bgcolor=t["BG_SURFACE"],
            border=ft.Border.only(bottom=ft.BorderSide(1, t["BORDER"])),
        )

        scrollable_table = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[self.data_table],
                        scroll=ft.ScrollMode.AUTO,
                    )
                ],
                scroll=ft.ScrollMode.AUTO,
                expand=True,
            ),
            expand=True,
            bgcolor=t["BG_SURFACE"],
        )

        resize_handle = ft.GestureDetector(
            content=ft.Container(
                content=ft.Icon(
                    ft.Icons.OPEN_IN_FULL_ROUNDED,
                    size=13,
                    color=t["TEXT_SECONDARY"],
                ),
                width=22,
                height=22,
                border_radius=6,
                bgcolor=t["BG_SUBTLE"],
                alignment=ft.Alignment.CENTER,
                tooltip="Arraste com o mouse para redimensionar a tabela",
            ),
            mouse_cursor=ft.MouseCursor.RESIZE_DOWN_RIGHT,
            drag_interval=8,
            on_pan_update=self._on_table_drag_resize,
        )

        pagination_footer = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text("Linhas/página:", size=12, color=t["TEXT_SECONDARY"]),
                            self.page_size_dropdown,
                        ],
                        spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        controls=[
                            self.page_info_text,
                            self.prev_page_button,
                            self.next_page_button,
                            resize_handle,
                        ],
                        spacing=4,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=12, vertical=4),
            bgcolor=t["BG_SURFACE"],
            border=ft.Border.only(top=ft.BorderSide(1, t["BORDER"])),
        )

        is_custom_size = self.custom_table_width is not None or self.custom_table_height is not None
        return ft.Container(
            content=ft.Column(
                controls=[table_header, scrollable_table, pagination_footer],
                spacing=0,
                expand=True,
            ),
            expand=not is_custom_size,
            width=self.custom_table_width,
            height=self.custom_table_height,
            bgcolor=t["BG_SURFACE"],
            border=ft.Border.all(1, t["BORDER"]),
            border_radius=14,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            shadow=ft.BoxShadow(blur_radius=8, color=t["SHADOW"]),
        )

    def _build_statusbar(self) -> ft.Container:
        t = self.theme
        return ft.Container(
            content=ft.Row(
                controls=[self.status_left_text, self.status_right_text],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            height=28,
            bgcolor=t["BG_SURFACE"],
            padding=ft.Padding.symmetric(horizontal=14, vertical=0),
            border=ft.Border.only(top=ft.BorderSide(1, t["BORDER"])),
        )

    # --- Interações responsivas (60+ FPS com updates cirúrgicos) ---

    def _on_window_resize(self, _=None):
        win_w = getattr(getattr(self.app_page, "window", None), "width", None) or getattr(self.app_page, "width", None)
        if not win_w:
            return
        if win_w < RESPONSIVE_COMPACT_BREAKPOINT and not self.sidebar_collapsed:
            self._apply_sidebar_state(collapsed=True, animate=True)
            _safe_update(self.sidebar_container)
            _safe_update(self.sidebar_toggle_btn)

    def toggle_theme(self, _=None):
        self.is_dark_mode = not self.is_dark_mode
        t = self.theme
        self.app_page.theme_mode = ft.ThemeMode.DARK if self.is_dark_mode else ft.ThemeMode.LIGHT
        self.app_page.bgcolor = t["BG_APP"]
        self._build_layout()
        self._sync_ui(update_page=True)

    def _apply_sidebar_state(self, collapsed: bool, width: Optional[float] = None, animate: bool = True):
        self.sidebar_collapsed = collapsed
        if width is not None and not collapsed:
            self.sidebar_width = max(SIDEBAR_MIN_WIDTH, min(SIDEBAR_MAX_WIDTH, width))

        self.sidebar_container.animate = (
            ft.Animation(160, ft.AnimationCurve.DECELERATE) if animate else None
        )
        self.sidebar_container.width = (
            SIDEBAR_COLLAPSED_WIDTH if self.sidebar_collapsed else self.sidebar_width
        )
        self.sidebar_container.padding = 6 if self.sidebar_collapsed else 12
        self.sidebar_expanded_content.visible = not self.sidebar_collapsed
        self.sidebar_collapsed_content.visible = self.sidebar_collapsed
        self.sidebar_toggle_btn.icon = (
            ft.Icons.MENU_ROUNDED if self.sidebar_collapsed else ft.Icons.MENU_OPEN_ROUNDED
        )
        self.sidebar_toggle_btn.tooltip = (
            "Expandir menu lateral" if self.sidebar_collapsed else "Recolher menu lateral"
        )

    def toggle_sidebar(self, _=None):
        self._user_pinned_sidebar = True
        self._apply_sidebar_state(collapsed=not self.sidebar_collapsed, animate=True)
        _safe_update(self.sidebar_container)
        _safe_update(self.sidebar_toggle_btn)

    def _on_sidebar_drag_start(self, _):
        self._user_pinned_sidebar = True
        self._sidebar_drag_width = float(
            SIDEBAR_COLLAPSED_WIDTH if self.sidebar_collapsed else self.sidebar_width
        )
        self.sidebar_container.animate = None

    def _on_sidebar_drag(self, event):
        delta_x = getattr(getattr(event, "local_delta", None), "x", 0) or 0
        if delta_x == 0:
            return
        now = time.monotonic()
        if now - self._drag_last_update < TARGET_FRAME_INTERVAL:
            return
        self._drag_last_update = now

        self._sidebar_drag_width = max(
            SIDEBAR_COLLAPSED_WIDTH,
            min(SIDEBAR_MAX_WIDTH, self._sidebar_drag_width + delta_x),
        )

        if self.sidebar_collapsed:
            if self._sidebar_drag_width >= SIDEBAR_EXPAND_THRESHOLD:
                self._apply_sidebar_state(
                    collapsed=False,
                    width=max(SIDEBAR_MIN_WIDTH, self._sidebar_drag_width),
                    animate=False,
                )
        else:
            if self._sidebar_drag_width <= SIDEBAR_COLLAPSE_THRESHOLD:
                self._apply_sidebar_state(collapsed=True, animate=False)
            else:
                self._apply_sidebar_state(
                    collapsed=False,
                    width=self._sidebar_drag_width,
                    animate=False,
                )
        # Update cirúrgico apenas da sidebar (não re-serializa a DataTable -> 60+ FPS)
        _safe_update(self.sidebar_container)

    def _on_sidebar_drag_end(self, _):
        self.sidebar_container.animate = ft.Animation(160, ft.AnimationCurve.DECELERATE)
        _safe_update(self.sidebar_container)
        _safe_update(self.sidebar_toggle_btn)

    def _on_table_drag_resize(self, event):
        delta = getattr(event, "local_delta", None)
        if delta is None:
            return
        now = time.monotonic()
        if now - self._drag_last_update < TARGET_FRAME_INTERVAL:
            return
        self._drag_last_update = now

        if self.custom_table_width is None or self.custom_table_height is None:
            win_w = getattr(getattr(self.app_page, "window", None), "width", None) or 1280
            win_h = getattr(getattr(self.app_page, "window", None), "height", None) or 760
            sidebar_w = SIDEBAR_COLLAPSED_WIDTH if self.sidebar_collapsed else self.sidebar_width
            self.custom_table_width = max(520, win_w - sidebar_w - 36)
            self.custom_table_height = max(320, win_h - 160)

        self.custom_table_width = max(460, min(1800, self.custom_table_width + delta.x))
        self.custom_table_height = max(240, min(1100, self.custom_table_height + delta.y))
        self.table_card_view.expand = False
        self.table_card_view.width = self.custom_table_width
        self.table_card_view.height = self.custom_table_height
        self.reset_size_button.visible = True
        _safe_update(self.table_card_view)

    def reset_table_size(self, _=None):
        self.custom_table_width = None
        self.custom_table_height = None
        self.table_card_view.width = None
        self.table_card_view.height = None
        self.table_card_view.expand = True
        self.reset_size_button.visible = False
        _safe_update(self.table_card_view)

    def toggle_density(self, _=None):
        self.compact_density = not self.compact_density
        self.density_button.content = "Compacta" if self.compact_density else "Confortável"
        self.density_button.icon = (
            ft.Icons.DENSITY_SMALL_ROUNDED if self.compact_density else ft.Icons.DENSITY_MEDIUM_ROUNDED
        )
        self.data_table.heading_row_height = 34 if self.compact_density else 38
        self.data_table.data_row_min_height = 26 if self.compact_density else 32
        self.data_table.data_row_max_height = 30 if self.compact_density else 36
        self.data_table.horizontal_margin = 12 if self.compact_density else 14
        self.data_table.column_spacing = 16 if self.compact_density else 22
        _safe_update(self.table_card_view)

    def _on_search_change(self, e):
        self.search_query = e.control.value or ""
        self.current_page = 0
        self._sync_ui(update_page=True)

    def _on_page_size_change(self, e):
        try:
            self.page_size = int(e.control.value)
        except (TypeError, ValueError):
            self.page_size = 50
        self.current_page = 0
        self._sync_ui(update_page=True)

    def _go_prev_page(self, _):
        if self.current_page > 0:
            self.current_page -= 1
            self._sync_ui(update_page=True)

    def _go_next_page(self, _):
        self.current_page += 1
        self._sync_ui(update_page=True)

    def _on_sort_column(self, col_name: str):
        if self.sort_column == col_name:
            self.sort_ascending = not self.sort_ascending
        else:
            self.sort_column = col_name
            self.sort_ascending = True
        self.current_page = 0
        self._sync_ui(update_page=True)

    # --- Sincronização da UI com DataSession ---

    def _sync_ui(self, update_page: bool = True) -> None:
        t = self.theme
        info = self.session.summary()
        has_data = self.session.has_data

        self.empty_state_view.visible = not has_data
        self.table_card_view.visible = has_data

        self.open_button.visible = has_data
        self.save_button.disabled = not has_data
        self.undo_button.disabled = not self.session.can_undo
        history_count = info["history_count"]
        self.undo_button.content = f"Desfazer ({history_count})" if history_count else "Desfazer"

        for button in self._data_action_buttons:
            button.disabled = not has_data

        if has_data:
            rows_count = info["rows"]
            cols_count = info["columns"]
            nulls_count = info["nulls"]
            dups_count = info["duplicates"]
            std_issues = info["standardization_issues"]
            file_name = info["file_name"]

            all_cols = self.session.columns
            if self.visible_columns is not None:
                valid_vis = [c for c in self.visible_columns if c in all_cols]
                self.visible_columns = valid_vis if valid_vis else None
            if self.sort_column and self.sort_column not in all_cols:
                self.sort_column = None

            active_vis = self.visible_columns if self.visible_columns is not None else all_cols
            if len(active_vis) < len(all_cols):
                self.columns_toolbar_button.content = f"Colunas ({len(active_vis)}/{len(all_cols)})"
            else:
                self.columns_toolbar_button.content = "Colunas"

            self.file_badge_text.value = file_name
            self.metric_rows_text.value = f"{rows_count:,}".replace(",", ".")
            self.metric_cols_text.value = str(cols_count)
            self.metric_nulls_text.value = f"{nulls_count:,}".replace(",", ".")
            self.metric_nulls_text.color = (
                t["WARNING_TEXT"] if nulls_count > 0 else t["SUCCESS_TEXT"]
            )
            self.metric_dups_text.value = f"{dups_count:,}".replace(",", ".")
            self.metric_dups_text.color = (
                t["WARNING_TEXT"] if dups_count > 0 else t["SUCCESS_TEXT"]
            )
            self.metric_std_text.value = f"{std_issues:,}".replace(",", ".")
            self.metric_std_text.color = (
                t["WARNING_TEXT"] if std_issues > 0 else t["SUCCESS_TEXT"]
            )

            self.std_issues_badge.visible = std_issues > 0
            self.std_issues_badge.content.value = str(std_issues)
            self.dups_badge.visible = dups_count > 0
            self.dups_badge.content.value = str(dups_count)
            self.nulls_badge.visible = nulls_count > 0
            self.nulls_badge.content.value = str(nulls_count)

            self.rail_std_dot.visible = std_issues > 0
            self.rail_dups_dot.visible = dups_count > 0
            self.rail_nulls_dot.visible = nulls_count > 0

            columns, rows, total_filtered = self.session.preview_table(
                limit=self.page_size,
                offset=self.current_page * self.page_size,
                search_query=self.search_query,
                visible_columns=self.visible_columns,
                sort_column=self.sort_column,
                sort_ascending=self.sort_ascending,
            )
            total_pages = max(1, math.ceil(total_filtered / self.page_size))
            if self.current_page >= total_pages:
                self.current_page = total_pages - 1
                columns, rows, total_filtered = self.session.preview_table(
                    limit=self.page_size,
                    offset=self.current_page * self.page_size,
                    search_query=self.search_query,
                    visible_columns=self.visible_columns,
                    sort_column=self.sort_column,
                    sort_ascending=self.sort_ascending,
                )

            start_idx = (self.current_page * self.page_size + 1) if total_filtered > 0 else 0
            end_idx = self.current_page * self.page_size + len(rows)

            if self.search_query.strip():
                self.preview_caption.value = f"· {total_filtered} de {rows_count} registros filtrados"
            else:
                self.preview_caption.value = f"· {rows_count} linhas × {len(columns)} colunas"

            self.page_info_text.value = (
                f"{start_idx}–{end_idx} de {total_filtered}  ·  Página {self.current_page + 1}/{total_pages}"
            )
            self.prev_page_button.disabled = self.current_page <= 0
            self.next_page_button.disabled = self.current_page >= total_pages - 1

            self.data_table.sort_column_index = (
                columns.index(self.sort_column) if self.sort_column in columns else None
            )
            self.data_table.sort_ascending = self.sort_ascending
            self.data_table.columns = [
                ft.DataColumn(
                    label=ft.Text(col, color=t["TEXT_PRIMARY"]),
                    on_sort=lambda _, c=col: self._on_sort_column(c),
                )
                for col in columns
            ] or [ft.DataColumn(ft.Text("Nenhum dado", color=t["TEXT_PRIMARY"]))]

            self.data_table.rows = [
                ft.DataRow(
                    color=t["BG_ZEBRA"] if idx % 2 == 1 else t["BG_SURFACE"],
                    cells=[
                        ft.DataCell(
                            ft.Text(
                                "—" if val is None else val,
                                size=12,
                                italic=(val is None),
                                color=t["TEXT_MUTED"] if val is None else t["TEXT_PRIMARY"],
                            )
                        )
                        for val in row
                    ],
                )
                for idx, row in enumerate(rows)
            ]

            self.status_left_text.value = f"Base ativa: {file_name}"
            self.status_right_text.value = (
                f"{rows_count:,} linhas · {cols_count} colunas · "
                f"{nulls_count:,} nulos · {dups_count:,} duplicatas · "
                f"{std_issues:,} erros de padrão"
            ).replace(",", ".")
        else:
            self.file_badge_text.value = "Nenhum arquivo aberto"
            self.metric_rows_text.value = "—"
            self.metric_cols_text.value = "—"
            self.metric_nulls_text.value = "—"
            self.metric_nulls_text.color = t["TEXT_PRIMARY"]
            self.metric_dups_text.value = "—"
            self.metric_dups_text.color = t["TEXT_PRIMARY"]
            self.metric_std_text.value = "—"
            self.metric_std_text.color = t["TEXT_PRIMARY"]
            self.std_issues_badge.visible = False
            self.dups_badge.visible = False
            self.nulls_badge.visible = False
            self.rail_std_dot.visible = False
            self.rail_dups_dot.visible = False
            self.rail_nulls_dot.visible = False
            self.status_left_text.value = "Pronto · Aguardando arquivo"
            self.status_right_text.value = "Formatos suportados: CSV, XLSX, XLS, ODS, JSON"

        if update_page:
            self.app_page.update()

    # --- Ações de arquivo e limpeza ---

    def _require_loaded_data(self) -> bool:
        if not self.session.has_data:
            self.show_snack_bar("Carregue um arquivo primeiro.")
            return False
        return True

    async def pick_file(self, _):
        try:
            if self._open_file_dialog is not None:
                file_path = self._open_file_dialog()
                if file_path:
                    self.load_file_path(file_path)
                return

            picked_files = await self.file_picker.pick_files(
                dialog_title="Selecione o arquivo de dados",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["csv", "xlsx", "xls", "ods", "json"],
                allow_multiple=False,
            )
            if not picked_files:
                return

            first = picked_files[0]
            if getattr(first, "path", None):
                self.load_file_path(first.path)
            elif getattr(first, "bytes", None):
                self.load_file_bytes(getattr(first, "name", "arquivo.csv"), first.bytes)
        except Exception as exc:
            self.show_snack_bar(f"Erro ao abrir seletor de arquivos: {exc}")

    async def save_file(self, _):
        if not self._require_loaded_data():
            return

        try:
            if self._save_file_dialog is not None:
                file_path = self._save_file_dialog()
            else:
                file_path = await self.file_picker.save_file(
                    dialog_title="Salvar dados limpos",
                    file_name="dados_limpos.csv",
                    file_type=ft.FilePickerFileType.CUSTOM,
                    allowed_extensions=["csv", "xlsx"],
                )
        except Exception as exc:
            self.show_snack_bar(f"Erro ao abrir janela de salvamento: {exc}")
            return

        if not file_path:
            return

        try:
            self.session.save_file(file_path)
            self.show_snack_bar("Arquivo salvo com sucesso!")
        except (data_io.DataIOError, ValueError) as exc:
            self.show_snack_bar(str(exc))

    def load_file_path(self, file_path: str):
        try:
            self.session.load_file(file_path)
            self._after_file_loaded()
            self.show_snack_bar("Arquivo carregado com sucesso!")
        except data_io.DataIOError as exc:
            self.show_snack_bar(str(exc))

    def load_file_bytes(self, file_name: str, raw_bytes: bytes):
        try:
            self.session.load_file_bytes(file_name, raw_bytes)
            self._after_file_loaded()
            self.show_snack_bar(f"Arquivo '{file_name}' carregado com sucesso!")
        except data_io.DataIOError as exc:
            self.show_snack_bar(str(exc))

    def _after_file_loaded(self):
        self.visible_columns = None
        self.sort_column = None
        self.sort_ascending = True
        self.search_query = ""
        self.search_field.value = ""
        self.current_page = 0
        # Recolhe o menu automaticamente para dar foco máximo à tabela (se usuário não fixou)
        if not self._user_pinned_sidebar and not self.sidebar_collapsed:
            self._apply_sidebar_state(collapsed=True, animate=True)
        self.update_table_view()

    def update_table_view(self):
        self._sync_ui(update_page=True)

    def remove_duplicates(self, _):
        if not self._require_loaded_data():
            return

        removed = self.session.remove_duplicates()
        self.update_table_view()
        if removed == 0:
            self.show_snack_bar("Nenhuma duplicata encontrada.")
        else:
            self.show_snack_bar(f"{removed} duplicatas removidas!")

    def open_standardization_check_dialog(self, _):
        if not self._require_loaded_data():
            return

        report = self.session.check_standardization()

        def handle_fix(selected_columns: List[str]) -> bool:
            if not selected_columns:
                self.show_snack_bar("Selecione pelo menos uma coluna para corrigir.")
                return False
            fixed = self.session.fix_standardization(columns=selected_columns)
            self.update_table_view()
            self.show_snack_bar(f"{fixed} registros padronizados com sucesso!")
            return True

        modals.open_standardization_check_modal(
            self.app_page, report, handle_fix, theme=self.theme
        )

    def open_columns_dialog(self, _):
        if not self._require_loaded_data():
            return

        all_cols = self.session.columns
        current_vis = self.visible_columns if self.visible_columns is not None else list(all_cols)

        def handle_view(selected: List[str]) -> bool:
            if not selected:
                self.show_snack_bar("Mantenha pelo menos uma coluna visível.")
                return False
            self.visible_columns = None if selected == all_cols else list(selected)
            self.current_page = 0
            self.update_table_view()
            self.show_snack_bar("Visualização de colunas atualizada!")
            return True

        def handle_data(selected: List[str]) -> bool:
            try:
                self.session.apply_column_model(selected)
            except ValueError as exc:
                self.show_snack_bar(str(exc))
                return False
            self.visible_columns = None
            self.current_page = 0
            self.update_table_view()
            self.show_snack_bar("Estrutura de colunas aplicada na base!")
            return True

        modals.open_columns_modal(
            self.app_page,
            all_cols,
            current_vis,
            handle_view,
            handle_data,
            theme=self.theme,
        )

    def open_standardize_dialog(self, _):
        if not self._require_loaded_data():
            return

        def handle_apply(column: Optional[str], case: str) -> bool:
            try:
                self.session.standardize(column=column, case=case)
            except ValueError as exc:
                self.show_snack_bar(str(exc))
                return False

            self.update_table_view()
            self.show_snack_bar("Dados padronizados com sucesso!")
            return True

        modals.open_standardize_modal(
            self.app_page, self.session.columns, handle_apply, theme=self.theme
        )

    def open_rename_dialog(self, _):
        if not self._require_loaded_data():
            return

        def handle_apply(old_name: str, new_name: str) -> bool:
            try:
                self.session.rename_column(old_name, new_name)
            except ValueError as exc:
                self.show_snack_bar(str(exc))
                return False

            cleaned_new = new_name.strip()
            if self.visible_columns is not None:
                self.visible_columns = [
                    cleaned_new if c == old_name else c for c in self.visible_columns
                ]
            if self.sort_column == old_name:
                self.sort_column = cleaned_new
            self.update_table_view()
            self.show_snack_bar(f"Coluna renomeada para '{cleaned_new}'.")
            return True

        modals.open_rename_modal(
            self.app_page, self.session.columns, handle_apply, theme=self.theme
        )

    def open_fill_na_dialog(self, _):
        if not self._require_loaded_data():
            return

        def handle_apply(raw_value: str, column: Optional[str]) -> bool:
            try:
                self.session.fill_na(raw_value, column=column)
            except ValueError as exc:
                self.show_snack_bar(str(exc))
                return False

            self.update_table_view()
            self.show_snack_bar("Valores nulos preenchidos!")
            return True

        modals.open_fill_na_modal(
            self.app_page, self.session.columns, handle_apply, theme=self.theme
        )

    def undo_action(self, _):
        if self.session.undo():
            self.update_table_view()
            self.show_snack_bar("Última ação desfeita.")
        else:
            self.show_snack_bar("Nenhuma ação para desfazer.")

    def show_snack_bar(self, text: str):
        t = self.theme
        self.app_page.overlay[:] = [
            control for control in self.app_page.overlay if not isinstance(control, ft.SnackBar)
        ]
        snack_bar = ft.SnackBar(
            content=ft.Text(text, color=t["SNACK_TEXT"]),
            bgcolor=t["SNACK_BG"],
        )
        self.app_page.overlay.append(snack_bar)
        snack_bar.open = True
        self.app_page.update()
