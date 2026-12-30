"""Diálogos modais da interface Flet com suporte a tema claro e escuro."""

from typing import Callable, Dict, List, Optional

import flet as ft

import paleta

ALL_COLUMNS_OPTION = "Todas as colunas"
CASE_OPTIONS = {
    "minúsculas": "lower",
    "maiúsculas": "upper",
    "título": "title",
}


def _resolve_theme(theme: Optional[Dict[str, str]]) -> Dict[str, str]:
    return theme if theme is not None else paleta.LIGHT_THEME


def _close_dialog(page: ft.Page, dialog: ft.AlertDialog) -> None:
    dialog.open = False
    update = getattr(page, "update", None)
    if not callable(update):
        return

    try:
        update()
    except (AttributeError, RuntimeError):
        pass


def _primary_action_style(t: Dict[str, str]) -> ft.ButtonStyle:
    return ft.ButtonStyle(
        bgcolor=t["ACCENT_PRIMARY"],
        color=t["TEXT_ON_ACCENT"],
        shape=ft.RoundedRectangleBorder(radius=8),
        padding=ft.Padding.symmetric(horizontal=18, vertical=10),
    )


def _secondary_action_style(t: Dict[str, str]) -> ft.ButtonStyle:
    return ft.ButtonStyle(
        color=t["TEXT_SECONDARY"],
        shape=ft.RoundedRectangleBorder(radius=8),
        padding=ft.Padding.symmetric(horizontal=14, vertical=10),
    )


def open_standardize_modal(
    page: ft.Page,
    columns: List[str],
    on_apply: Callable[[Optional[str], str], bool],
    theme: Optional[Dict[str, str]] = None,
) -> ft.AlertDialog:
    t = _resolve_theme(theme)
    options = [ALL_COLUMNS_OPTION] + list(columns)
    col_dropdown = ft.Dropdown(
        options=[ft.dropdown.Option(c) for c in options],
        value=options[0],
        label="Coluna",
        width=360,
        filled=True,
        fill_color=t["INPUT_BG"],
        bgcolor=t["BG_SURFACE"],
        border_color=t["BORDER_STRONG"],
        focused_border_color=t["ACCENT_PRIMARY"],
        color=t["TEXT_PRIMARY"],
        label_style=ft.TextStyle(color=t["TEXT_SECONDARY"]),
    )
    case_dropdown = ft.Dropdown(
        options=[ft.dropdown.Option(label) for label in CASE_OPTIONS],
        value="minúsculas",
        label="Formato de texto",
        width=360,
        filled=True,
        fill_color=t["INPUT_BG"],
        bgcolor=t["BG_SURFACE"],
        border_color=t["BORDER_STRONG"],
        focused_border_color=t["ACCENT_PRIMARY"],
        color=t["TEXT_PRIMARY"],
        label_style=ft.TextStyle(color=t["TEXT_SECONDARY"]),
    )

    def close_dialog(_=None):
        _close_dialog(page, dialog)

    def apply(_):
        selected_col = None if col_dropdown.value == ALL_COLUMNS_OPTION else col_dropdown.value
        target_case = CASE_OPTIONS.get(case_dropdown.value, "lower")
        if on_apply(selected_col, target_case):
            close_dialog()

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=t["BG_SURFACE"],
        shape=ft.RoundedRectangleBorder(radius=14),
        title=ft.Text(
            "Padronizar Textos",
            size=18,
            weight=ft.FontWeight.W_600,
            color=t["TEXT_PRIMARY"],
        ),
        content=ft.Column(
            [
                ft.Text(
                    "Remove acentos e espaços extras e aplica a capitalização escolhida.",
                    size=13,
                    color=t["TEXT_SECONDARY"],
                ),
                col_dropdown,
                case_dropdown,
            ],
            spacing=12,
            tight=True,
            width=360,
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=close_dialog, style=_secondary_action_style(t)),
            ft.FilledButton("Aplicar", on_click=apply, style=_primary_action_style(t)),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.show_dialog(dialog)
    return dialog


def open_rename_modal(
    page: ft.Page,
    columns: List[str],
    on_apply: Callable[[str, str], bool],
    theme: Optional[Dict[str, str]] = None,
) -> ft.AlertDialog:
    t = _resolve_theme(theme)
    col_dropdown = ft.Dropdown(
        options=[ft.dropdown.Option(c) for c in columns],
        value=columns[0] if columns else None,
        label="Coluna atual",
        width=360,
        filled=True,
        fill_color=t["INPUT_BG"],
        bgcolor=t["BG_SURFACE"],
        border_color=t["BORDER_STRONG"],
        focused_border_color=t["ACCENT_PRIMARY"],
        color=t["TEXT_PRIMARY"],
        label_style=ft.TextStyle(color=t["TEXT_SECONDARY"]),
    )
    new_name_field = ft.TextField(
        label="Novo nome da coluna",
        hint_text="Ex.: nome_cliente",
        width=360,
        filled=True,
        fill_color=t["INPUT_BG"],
        border_color=t["BORDER_STRONG"],
        focused_border_color=t["ACCENT_PRIMARY"],
        color=t["TEXT_PRIMARY"],
        label_style=ft.TextStyle(color=t["TEXT_SECONDARY"]),
        hint_style=ft.TextStyle(color=t["TEXT_MUTED"]),
    )

    def close_dialog(_=None):
        _close_dialog(page, dialog)

    def apply(_):
        if on_apply(col_dropdown.value, new_name_field.value or ""):
            close_dialog()

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=t["BG_SURFACE"],
        shape=ft.RoundedRectangleBorder(radius=14),
        title=ft.Text(
            "Renomear Coluna",
            size=18,
            weight=ft.FontWeight.W_600,
            color=t["TEXT_PRIMARY"],
        ),
        content=ft.Column(
            [col_dropdown, new_name_field],
            spacing=12,
            tight=True,
            width=360,
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=close_dialog, style=_secondary_action_style(t)),
            ft.FilledButton("Salvar", on_click=apply, style=_primary_action_style(t)),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.show_dialog(dialog)
    return dialog


def open_fill_na_modal(
    page: ft.Page,
    columns: List[str],
    on_apply: Callable[[str, Optional[str]], bool],
    theme: Optional[Dict[str, str]] = None,
) -> ft.AlertDialog:
    t = _resolve_theme(theme)
    options = [ALL_COLUMNS_OPTION] + list(columns)
    col_dropdown = ft.Dropdown(
        options=[ft.dropdown.Option(c) for c in options],
        value=ALL_COLUMNS_OPTION,
        label="Coluna alvo",
        width=360,
        filled=True,
        fill_color=t["INPUT_BG"],
        bgcolor=t["BG_SURFACE"],
        border_color=t["BORDER_STRONG"],
        focused_border_color=t["ACCENT_PRIMARY"],
        color=t["TEXT_PRIMARY"],
        label_style=ft.TextStyle(color=t["TEXT_SECONDARY"]),
    )
    value_field = ft.TextField(
        label="Valor para preencher",
        hint_text="Ex.: 0, 1.5 ou Não Informado",
        width=360,
        filled=True,
        fill_color=t["INPUT_BG"],
        border_color=t["BORDER_STRONG"],
        focused_border_color=t["ACCENT_PRIMARY"],
        color=t["TEXT_PRIMARY"],
        label_style=ft.TextStyle(color=t["TEXT_SECONDARY"]),
        hint_style=ft.TextStyle(color=t["TEXT_MUTED"]),
    )

    def close_dialog(_=None):
        _close_dialog(page, dialog)

    def apply(_):
        selected_col = None if col_dropdown.value == ALL_COLUMNS_OPTION else col_dropdown.value
        if on_apply(value_field.value or "", selected_col):
            close_dialog()

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=t["BG_SURFACE"],
        shape=ft.RoundedRectangleBorder(radius=14),
        title=ft.Text(
            "Preencher Valores Nulos",
            size=18,
            weight=ft.FontWeight.W_600,
            color=t["TEXT_PRIMARY"],
        ),
        content=ft.Column(
            [
                col_dropdown,
                value_field,
                ft.Text(
                    "Ao aplicar em todas as colunas, números preenchem apenas colunas numéricas e textos apenas colunas textuais.",
                    size=12,
                    color=t["TEXT_SECONDARY"],
                ),
            ],
            spacing=12,
            tight=True,
            width=360,
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=close_dialog, style=_secondary_action_style(t)),
            ft.FilledButton("Aplicar", on_click=apply, style=_primary_action_style(t)),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.show_dialog(dialog)
    return dialog


def open_standardization_check_modal(
    page: ft.Page,
    report: Dict,
    on_fix: Callable[[List[str]], bool],
    theme: Optional[Dict[str, str]] = None,
) -> ft.AlertDialog:
    """Exibe diagnóstico de erros de capitalização/espaçamento e corrige com 1 clique."""
    t = _resolve_theme(theme)
    col_entries = report.get("columns", [])
    total_issues = report.get("total_issues", 0)
    checkboxes: List[tuple] = []

    def close_dialog(_=None):
        _close_dialog(page, dialog)

    if not col_entries:
        content = ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE_ROUNDED, color=t["SUCCESS_TEXT"], size=24),
                        ft.Text(
                            "Nenhum erro de padronização encontrado!",
                            size=14,
                            weight=ft.FontWeight.W_600,
                            color=t["TEXT_PRIMARY"],
                        ),
                    ],
                    spacing=10,
                ),
                ft.Text(
                    "Nomes próprios, cidades, estados e categorias já seguem capitalização e espaçamento consistentes.",
                    size=12,
                    color=t["TEXT_SECONDARY"],
                ),
            ],
            spacing=10,
            tight=True,
            width=440,
        )
        actions = [
            ft.FilledButton("Fechar", on_click=close_dialog, style=_primary_action_style(t)),
        ]
    else:
        item_cards = []
        for entry in col_entries:
            col_name = entry["column"]
            cb = ft.Checkbox(value=True, active_color=t["ACCENT_PRIMARY"])
            checkboxes.append((col_name, cb))

            tag = "Sigla UF" if entry.get("is_state") else "Nome / Texto"
            sample_lines = [
                ft.Text(
                    f"'{before}'  →  '{after}'",
                    size=11,
                    color=t["TEXT_SECONDARY"],
                )
                for before, after in entry.get("samples", [])
            ]

            item_cards.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    cb,
                                    ft.Text(
                                        col_name,
                                        size=13,
                                        weight=ft.FontWeight.W_600,
                                        color=t["TEXT_PRIMARY"],
                                        expand=True,
                                    ),
                                    ft.Container(
                                        content=ft.Text(
                                            f"{tag} · {entry['count']} ocorrências",
                                            size=11,
                                            weight=ft.FontWeight.W_600,
                                            color=t["WARNING_TEXT"],
                                        ),
                                        bgcolor=t["WARNING_BG"],
                                        padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                                        border_radius=8,
                                    ),
                                ],
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Container(
                                content=ft.Column(sample_lines, spacing=2, tight=True),
                                padding=ft.Padding.only(left=36),
                            ),
                        ],
                        spacing=4,
                        tight=True,
                    ),
                    bgcolor=t["BG_SUBTLE"],
                    border=ft.Border.all(1, t["BORDER"]),
                    border_radius=10,
                    padding=10,
                )
            )

        def apply_fix(_):
            selected = [col_name for col_name, cb in checkboxes if cb.value]
            if on_fix(selected):
                close_dialog()

        content = ft.Column(
            [
                ft.Text(
                    f"Foram encontrados {total_issues} registros fora do padrão em {len(col_entries)} coluna(s). "
                    "Selecione quais deseja corrigir automaticamente:",
                    size=12,
                    color=t["TEXT_SECONDARY"],
                ),
                ft.Container(
                    content=ft.Column(item_cards, spacing=8, scroll=ft.ScrollMode.AUTO),
                    height=min(320, max(120, len(item_cards) * 96)),
                    width=480,
                ),
            ],
            spacing=12,
            tight=True,
            width=480,
        )
        actions = [
            ft.TextButton("Cancelar", on_click=close_dialog, style=_secondary_action_style(t)),
            ft.FilledButton("Corrigir selecionadas", on_click=apply_fix, style=_primary_action_style(t)),
        ]

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=t["BG_SURFACE"],
        shape=ft.RoundedRectangleBorder(radius=14),
        title=ft.Text(
            "Verificador de Padronização",
            size=18,
            weight=ft.FontWeight.W_600,
            color=t["TEXT_PRIMARY"],
        ),
        content=content,
        actions=actions,
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.show_dialog(dialog)
    return dialog


def open_columns_modal(
    page: ft.Page,
    all_columns: List[str],
    visible_columns: List[str],
    on_apply_view: Callable[[List[str]], bool],
    on_apply_data: Callable[[List[str]], bool],
    theme: Optional[Dict[str, str]] = None,
) -> ft.AlertDialog:
    """Permite escolher quais colunas exibir/manter e reordená-las para modelar a tabela."""
    t = _resolve_theme(theme)

    # Ordem inicial: colunas visíveis primeiro, depois as ocultas
    ordered = [c for c in visible_columns if c in all_columns] + [
        c for c in all_columns if c not in visible_columns
    ]
    checked_map = {c: (c in visible_columns) for c in ordered}
    list_container = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO)

    def refresh_rows(update_ui: bool = True):
        list_container.controls.clear()
        for idx, col_name in enumerate(ordered):
            def on_toggle(e, name=col_name):
                checked_map[name] = bool(e.control.value)

            def move_up(_, index=idx):
                if index > 0:
                    ordered[index - 1], ordered[index] = ordered[index], ordered[index - 1]
                    refresh_rows(True)

            def move_down(_, index=idx):
                if index < len(ordered) - 1:
                    ordered[index + 1], ordered[index] = ordered[index], ordered[index + 1]
                    refresh_rows(True)

            list_container.controls.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Checkbox(
                                value=checked_map[col_name],
                                on_change=on_toggle,
                                active_color=t["ACCENT_PRIMARY"],
                            ),
                            ft.Text(
                                col_name,
                                size=13,
                                color=t["TEXT_PRIMARY"],
                                weight=ft.FontWeight.W_500,
                                expand=True,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.ARROW_UPWARD_ROUNDED,
                                icon_size=16,
                                icon_color=t["TEXT_SECONDARY"],
                                disabled=(idx == 0),
                                tooltip="Mover para cima",
                                on_click=move_up,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.ARROW_DOWNWARD_ROUNDED,
                                icon_size=16,
                                icon_color=t["TEXT_SECONDARY"],
                                disabled=(idx == len(ordered) - 1),
                                tooltip="Mover para baixo",
                                on_click=move_down,
                            ),
                        ],
                        spacing=4,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    bgcolor=t["BG_SUBTLE"],
                    border=ft.Border.all(1, t["BORDER"]),
                    border_radius=8,
                    padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                )
            )
        if update_ui:
            try:
                page.update()
            except (AttributeError, RuntimeError):
                pass

    refresh_rows(update_ui=False)

    def select_all(_):
        for c in ordered:
            checked_map[c] = True
        refresh_rows(True)

    def reset_order(_):
        ordered[:] = list(all_columns)
        for c in ordered:
            checked_map[c] = True
        refresh_rows(True)

    def close_dialog(_=None):
        _close_dialog(page, dialog)

    def _selected_columns() -> List[str]:
        return [c for c in ordered if checked_map.get(c, False)]

    def apply_view(_):
        if on_apply_view(_selected_columns()):
            close_dialog()

    def apply_data(_):
        if on_apply_data(_selected_columns()):
            close_dialog()

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=t["BG_SURFACE"],
        shape=ft.RoundedRectangleBorder(radius=14),
        title=ft.Text(
            "Modelar Colunas da Tabela",
            size=18,
            weight=ft.FontWeight.W_600,
            color=t["TEXT_PRIMARY"],
        ),
        content=ft.Column(
            [
                ft.Text(
                    "Marque as colunas desejadas e use as setas para reordenar. "
                    "Você pode aplicar apenas na visualização ou alterar a base.",
                    size=12,
                    color=t["TEXT_SECONDARY"],
                ),
                ft.Row(
                    [
                        ft.TextButton("Marcar todas", on_click=select_all, style=_secondary_action_style(t)),
                        ft.TextButton("Ordem original", on_click=reset_order, style=_secondary_action_style(t)),
                    ],
                    spacing=8,
                ),
                ft.Container(
                    content=list_container,
                    height=min(300, max(120, len(ordered) * 48)),
                    width=430,
                ),
            ],
            spacing=10,
            tight=True,
            width=430,
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=close_dialog, style=_secondary_action_style(t)),
            ft.OutlinedButton(
                "Só na visualização",
                on_click=apply_view,
                style=ft.ButtonStyle(
                    color=t["TEXT_PRIMARY"],
                    side=ft.BorderSide(1, t["BORDER_STRONG"]),
                    shape=ft.RoundedRectangleBorder(radius=8),
                ),
            ),
            ft.FilledButton("Aplicar na base", on_click=apply_data, style=_primary_action_style(t)),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.show_dialog(dialog)
    return dialog
