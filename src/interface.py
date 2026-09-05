import flet as ft
import pandas as pd
import tkinter as tk
import time
from tkinter import filedialog
import cleaner
import modals
import paleta

class DataCleanerApp(ft.Column):
    def __init__(self, page: ft.Page):
        super().__init__(expand=True, spacing=0)
        self.app_page = page  # Alterado de self.page para self.app_page
        self.data = None
        self.data_history = []
        self.table_width = 1100
        self.table_height = 460
        self._resize_pending_x = 0
        self._resize_pending_y = 0
        self._last_resize_update = 0.0

        self.data_table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text("Nenhum arquivo carregado"))],
            rows=[],
            horizontal_margin=8,
            column_spacing=12,
            heading_row_height=32,
            data_row_min_height=28,
            data_row_max_height=32,
            divider_thickness=0.5
        )

        # Estrutura limpa dividida em blocos independentes
        self.controls = [
            self._build_header(),
            ft.Divider(height=15, color="transparent"),
            self._build_toolbar(),
            ft.Divider(height=15, color="transparent"),
            self._build_table() # A tabela fica isolada no seu próprio retângulo
        ]

    def _build_header(self):
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Text("DataPolisher Studio", size=26, weight=ft.FontWeight.BOLD, color=paleta.PRINCETON_ORANGE),
                    ft.Text("Higienização inteligente de dados", size=13, italic=True, color=paleta.LAVENDER_PURPLE),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN
            ),
            padding=10 # Valor numérico direto, compatível com qualquer versão do Flet
        )

    def _build_toolbar(self):
        estilo_botao = ft.ButtonStyle(
            bgcolor=paleta.ROYAL_VIOLET,
            color=paleta.LIGHT_TEXT,
            shape=ft.RoundedRectangleBorder(radius=10),
            padding=12
        )

        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.ElevatedButton("Carregar Arquivo", icon=ft.Icons.FILE_UPLOAD, on_click=self.pick_file, style=estilo_botao),
                    ft.ElevatedButton("Remover Duplicatas", icon=ft.Icons.DELETE, on_click=self.remove_duplicates, style=estilo_botao),
                    ft.ElevatedButton("Preencher Nulos", icon=ft.Icons.EDIT, on_click=lambda e: modals.open_fill_na_modal(self), style=estilo_botao),
                    ft.ElevatedButton("Padronizar", icon=ft.Icons.TEXT_FORMAT, on_click=lambda e: modals.open_standardize_modal(self), style=estilo_botao),
                    ft.ElevatedButton("Renomear Coluna", icon=ft.Icons.EDIT_ATTRIBUTES, on_click=lambda e: modals.open_rename_modal(self), style=estilo_botao),
                    ft.ElevatedButton("Desfazer", icon=ft.Icons.UNDO, on_click=self.undo_action, style=estilo_botao),
                    ft.ElevatedButton("Salvar", icon=ft.Icons.SAVE, bgcolor=paleta.PUMPKIN_SPICE, color=paleta.LIGHT_TEXT, on_click=self.save_file, style=estilo_botao),
                ],
                spacing=8,
                alignment=ft.MainAxisAlignment.START,
                wrap=True
            ),
            padding=10
        )

    def _build_table(self):
        # Isola o scroll duplo estritamente dentro do retângulo da tabela
        tabela_com_scroll = ft.Row(
            controls=[
                ft.Column(
                    controls=[self.data_table],
                    scroll=ft.ScrollMode.ALWAYS,
                )
            ],
            scroll=ft.ScrollMode.ALWAYS,
            expand=True
        )

        resize_handle = ft.GestureDetector(
            content=ft.Container(
                width=18,
                height=18,
                bgcolor=paleta.AMBER_GLOW,
                border_radius=3,
                tooltip="Arraste para redimensionar",
            ),
            mouse_cursor=ft.MouseCursor.RESIZE_DOWN_RIGHT,
            drag_interval=16,
            on_pan_update=self._resize_table,
            on_pan_end=self._finish_resize,
        )

        self.table_panel = ft.Container(
            content=ft.Stack(
                controls=[
                    tabela_com_scroll,
                    ft.Container(content=resize_handle, right=0, bottom=0),
                ],
                expand=True,
            ),
            bgcolor=paleta.TABLE_BACKGROUND,
            border_radius=8,
            padding=4,
            height=self.table_height,
            width=self.table_width,
            animate=ft.Animation(50, ft.AnimationCurve.LINEAR),
            shadow=ft.BoxShadow(blur_radius=4, color=paleta.SHADOW)
        )
        return self.table_panel

    def _resize_table(self, event):
        delta = event.local_delta
        self._resize_pending_x += delta.x
        self._resize_pending_y += delta.y

        self._apply_pending_resize()

    def _finish_resize(self, event):
        self._apply_pending_resize(force=True)

    def _apply_pending_resize(self, force=False):
        if self._resize_pending_x == 0 and self._resize_pending_y == 0:
            return

        now = time.monotonic()
        if not force and now - self._last_resize_update < (1 / 30):
            return

        self.table_width = max(640, min(1400, self.table_width + self._resize_pending_x))
        self.table_height = max(280, min(720, self.table_height + self._resize_pending_y))
        self._resize_pending_x = 0
        self._resize_pending_y = 0
        self._last_resize_update = now

        self.table_panel.width = self.table_width
        self.table_panel.height = self.table_height
        self.table_panel.update()

    def pick_file(self, _):
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        
        file_path = filedialog.askopenfilename(
            title="Selecione o arquivo de dados",
            filetypes=[("Planilhas e Dados", "*.csv *.xlsx *.xls *.ods *.json")]
        )
        root.destroy()
        
        if file_path:
            self.load_file_path(file_path)

    def save_file(self, _):
        if self.data is None:
            self.show_snack_bar("Carregue um arquivo primeiro.")
            return
            
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            title="Salvar dados limpos",
            initialfile="dados_limpos.csv",
            filetypes=[("CSV", "*.csv"), ("Excel", "*.xlsx")]
        )
        root.destroy()
        
        if file_path:
            try:
                if file_path.lower().endswith((".xlsx", ".xls")):
                    self.data.to_excel(file_path, index=False)
                else:
                    self.data.to_csv(file_path, index=False)
                self.show_snack_bar("Arquivo salvo com sucesso!")
            except Exception as exc:
                self.show_snack_bar(f"Erro ao salvar arquivo: {exc}")

    def load_file_path(self, file_path):
        if not file_path or not str(file_path).strip():
            self.show_snack_bar("Nenhum arquivo foi selecionado.")
            return

        extension = file_path.lower().rsplit(".", 1)[-1] if "." in file_path else ""
        supported_extensions = {"csv", "xlsx", "xls", "ods", "json"}
        if extension not in supported_extensions:
            self.show_snack_bar("Formato não suportado. Use CSV, Excel, ODS ou JSON.")
            return

        try:
            if extension == "csv":
                loaded_data = pd.read_csv(file_path)
            elif extension in ("xlsx", "xls"):
                loaded_data = pd.read_excel(file_path)
            elif extension == "ods":
                loaded_data = pd.read_excel(file_path, engine="odf")
            elif extension == "json":
                loaded_data = pd.read_json(file_path)

            if loaded_data.empty or len(loaded_data.columns) == 0:
                self.show_snack_bar("O arquivo está vazio ou não contém dados.")
                return

            self.data = loaded_data
            self.data_history = []
            self.update_table_view()
            self.show_snack_bar("Arquivo carregado com sucesso!")
        except pd.errors.EmptyDataError:
            self.show_snack_bar("O arquivo está vazio ou não contém dados.")
        except (OSError, UnicodeDecodeError, ValueError, ImportError):
            self.show_snack_bar("Não foi possível ler o arquivo. Ele pode estar corrompido ou inválido.")
        except Exception as exc:
            self.show_snack_bar(f"Erro ao ler arquivo: {exc}")

    def update_table_view(self):
        if self.data is not None:
            preview_data = self.data.head(100)
            columns = [
                ft.DataColumn(ft.Text(str(col), size=12, weight=ft.FontWeight.BOLD))
                for col in preview_data.columns
            ]
            self.data_table.columns = columns or [ft.DataColumn(ft.Text("Nenhum dado"))]
            self.data_table.rows = [
                ft.DataRow(cells=[ft.DataCell(ft.Text(str(val), size=12)) for val in row])
                for row in preview_data.values
            ]
            self.app_page.update()

    def remove_duplicates(self, e):
        if self.data is not None:
            self.data_history.append(self.data.copy())
            original_len = len(self.data)
            self.data = cleaner.remove_duplicates(self.data)
            new_len = len(self.data)
            self.update_table_view()
            self.show_snack_bar(f"{original_len - new_len} duplicatas removidas!")

    def undo_action(self, e):
        if self.data_history:
            self.data = self.data_history.pop()
            self.update_table_view()
            self.show_snack_bar("Última ação desfeita.")

    def show_snack_bar(self, text):
        snack_bar = ft.SnackBar(ft.Text(text))
        self.app_page.overlay.append(snack_bar)
        snack_bar.open = True
        self.app_page.update()