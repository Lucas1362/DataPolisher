import asyncio
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft
import pandas as pd

import cleaner
import data_io
from interface import DataCleanerApp
from state import DataSession


class FakePage:
    """Página Flet mínima para testar interface e modais em modo headless."""

    def __init__(self):
        self.overlay = []
        self.services = []
        self.dialogs = []
        self.update_calls = 0

    def update(self):
        self.update_calls += 1

    def show_dialog(self, dialog):
        dialog.open = True
        self.dialogs.append(dialog)


class CleanerTestCase(unittest.TestCase):
    def test_standardize_text_normalizes_accents_spaces_and_case(self):
        self.assertEqual(cleaner.standardize_text("  São\n  Paulo  "), "sao paulo")
        self.assertEqual(cleaner.standardize_text("joão silva", case="upper"), "JOAO SILVA")
        self.assertEqual(cleaner.standardize_text("maria  clara", case="title"), "Maria Clara")
        self.assertTrue(pd.isna(cleaner.standardize_text(float("nan"))))

    def test_standardize_dataframe_single_and_all_columns(self):
        df = pd.DataFrame({
            "nome": ["  JoãO ", "MARIA", " Ana "],
            "cidade": ["São Paulo", "Rio de Janeiro", "  Recife "],
            "idade": [20, 30, 40],
        })

        single = cleaner.standardize_dataframe(df, column="nome", case="lower")
        self.assertEqual(list(single["nome"]), ["joao", "maria", "ana"])
        self.assertEqual(list(single["cidade"]), ["São Paulo", "Rio de Janeiro", "  Recife "])

        all_cols = cleaner.standardize_dataframe(df, case="upper")
        self.assertEqual(list(all_cols["nome"]), ["JOAO", "MARIA", "ANA"])
        self.assertEqual(list(all_cols["cidade"]), ["SAO PAULO", "RIO DE JANEIRO", "RECIFE"])
        self.assertEqual(list(all_cols["idade"]), [20, 30, 40])

    def test_standardize_dataframe_invalid_column_raises(self):
        df = pd.DataFrame({"nome": ["Ana"]})
        with self.assertRaises(ValueError):
            cleaner.standardize_dataframe(df, column="inexistente")

    def test_parse_fill_value(self):
        self.assertEqual(cleaner.parse_fill_value(" 42 "), 42)
        self.assertEqual(cleaner.parse_fill_value("3.5"), 3.5)
        self.assertEqual(cleaner.parse_fill_value("Não Informado"), "Não Informado")
        with self.assertRaises(ValueError):
            cleaner.parse_fill_value("   ")

    def test_fill_na_intelligent(self):
        df = pd.DataFrame({"a": [1.0, None], "b": ["x", None]})
        filled_col = cleaner.fill_na_intelligent(df, 0, coluna="a")
        self.assertEqual(list(filled_col["a"]), [1.0, 0.0])
        self.assertTrue(pd.isna(filled_col["b"].iloc[1]))

        filled_all = cleaner.fill_na_intelligent(df, "vazio")
        self.assertEqual(filled_all["b"].iloc[1], "vazio")

    def test_rename_filter_and_delete_column(self):
        df = pd.DataFrame({"nome": ["Ana"], "idade": [25]})

        renamed = cleaner.rename_column(df, "nome", " cliente ")
        self.assertEqual(list(renamed.columns), ["cliente", "idade"])

        with self.assertRaises(ValueError):
            cleaner.rename_column(df, "nome", "idade")
        with self.assertRaises(ValueError):
            cleaner.rename_column(df, "nome", "   ")

        filtered = cleaner.filter_column(df, "nome")
        self.assertEqual(list(filtered.columns), ["nome"])

        deleted = cleaner.delete_column(df, "idade")
        self.assertEqual(list(deleted.columns), ["nome"])

    def test_proper_name_checker_and_fixer(self):
        df = pd.DataFrame({
            "id_pedido": ["PED-1001", "PED-1002"],
            "cliente": ["  ana   paula ", "João Silva"],
            "cidade": ["rio de janeiro", "BELO  HORIZONTE"],
            "estado": ["rj", "MG"],
            "categoria": ["  eletrônicos ", "Eletrônicos"],
        })

        report = cleaner.detect_standardization_issues(df)
        self.assertEqual(report["total_issues"], 5)
        cols_found = {entry["column"] for entry in report["columns"]}
        self.assertEqual(cols_found, {"cliente", "cidade", "estado", "categoria"})

        fixed = cleaner.fix_standardization_issues(df)
        self.assertEqual(list(fixed["id_pedido"]), ["PED-1001", "PED-1002"])
        self.assertEqual(list(fixed["cliente"]), ["Ana Paula", "João Silva"])
        self.assertEqual(list(fixed["cidade"]), ["Rio de Janeiro", "Belo Horizonte"])
        self.assertEqual(list(fixed["estado"]), ["RJ", "MG"])
        self.assertEqual(list(fixed["categoria"]), ["Eletrônicos", "Eletrônicos"])
        self.assertEqual(cleaner.detect_standardization_issues(fixed)["total_issues"], 0)

    def test_select_and_order_columns_and_sort(self):
        df = pd.DataFrame({"a": [3, 1, 2], "b": ["c", "a", "b"], "c": [10, 20, 30]})
        modeled = cleaner.select_and_order_columns(df, ["c", "a"])
        self.assertEqual(list(modeled.columns), ["c", "a"])

        sorted_df = cleaner.sort_dataframe(df, "a", ascending=True)
        self.assertEqual(list(sorted_df["a"]), [1, 2, 3])


class DataIOAndSessionTestCase(unittest.TestCase):
    def test_load_and_save_csv_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            src_csv = Path(tmp_dir) / "entrada.csv"
            out_csv = Path(tmp_dir) / "saida.csv"
            pd.DataFrame({"nome": ["Ana", "Ana"], "nota": [10, 10]}).to_csv(src_csv, index=False)

            session = DataSession(max_history=2)
            session.load_file(str(src_csv))
            self.assertTrue(session.has_data)
            self.assertEqual(session.columns, ["nome", "nota"])

            removed = session.remove_duplicates()
            self.assertEqual(removed, 1)
            self.assertEqual(len(session.data), 1)
            self.assertTrue(session.can_undo)

            session.save_file(str(out_csv))
            reloaded = data_io.load_dataframe(str(out_csv))
            self.assertEqual(len(reloaded), 1)

            self.assertTrue(session.undo())
            self.assertEqual(len(session.data), 2)

    def test_session_history_respects_max_limit(self):
        session = DataSession(max_history=2)
        session.set_data(pd.DataFrame({"col": ["a", "b"]}))
        session.rename_column("col", "col1")
        session.rename_column("col1", "col2")
        session.rename_column("col2", "col3")

        self.assertEqual(len(session.history), 2)
        self.assertTrue(session.undo())
        self.assertEqual(session.columns, ["col2"])
        self.assertTrue(session.undo())
        self.assertEqual(session.columns, ["col1"])
        self.assertFalse(session.undo())

    def test_load_dataframe_rejects_unsupported_and_empty_files(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            bad_ext = Path(tmp_dir) / "arquivo.txt"
            bad_ext.write_text("abc", encoding="utf-8")
            with self.assertRaises(data_io.DataIOError):
                data_io.load_dataframe(str(bad_ext))

            empty_csv = Path(tmp_dir) / "vazio.csv"
            empty_csv.write_text("", encoding="utf-8")
            with self.assertRaises(data_io.DataIOError):
                data_io.load_dataframe(str(empty_csv))


class FletInterfaceTestCase(unittest.TestCase):
    def test_app_loads_csv_updates_table_and_cleans_snackbar_overlay(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "dados.csv"
            pd.DataFrame({"nome": ["  João ", "  João "], "valor": [1.0, 1.0]}).to_csv(
                csv_path, index=False
            )

            page = FakePage()
            app = DataCleanerApp(
                page,
                open_file_dialog=lambda: str(csv_path),
                save_file_dialog=lambda: "",
            )

            self.assertTrue(app.empty_state_view.visible)
            self.assertFalse(app.table_card_view.visible)
            self.assertTrue(app.save_button.disabled)
            self.assertTrue(app.undo_button.disabled)
            self.assertTrue(app.btn_remove_duplicates.disabled)

            asyncio.run(app.pick_file(None))
            self.assertFalse(app.empty_state_view.visible)
            self.assertTrue(app.table_card_view.visible)
            self.assertFalse(app.save_button.disabled)
            self.assertFalse(app.btn_remove_duplicates.disabled)
            self.assertEqual(app.file_badge_text.value, "dados.csv")
            self.assertTrue(app.dups_badge.visible)
            self.assertEqual(app.dups_badge.content.value, "1")
            self.assertEqual(len(app.data_table.columns), 2)
            self.assertEqual(len(app.data_table.rows), 2)

            app.remove_duplicates(None)
            self.assertEqual(len(app.data_table.rows), 1)
            self.assertFalse(app.undo_button.disabled)
            self.assertEqual(app.undo_button.content, "Desfazer (1)")
            self.assertFalse(app.dups_badge.visible)

            app.undo_action(None)
            self.assertEqual(len(app.data_table.rows), 2)
            self.assertTrue(app.undo_button.disabled)
            self.assertEqual(app.undo_button.content, "Desfazer")

            snackbars = [c for c in page.overlay if isinstance(c, ft.SnackBar)]
            self.assertEqual(len(snackbars), 1)

    def test_null_cells_render_as_clean_dash_and_show_null_badge(self):
        page = FakePage()
        session = DataSession()
        session.set_data(pd.DataFrame({"nome": ["Ana", None], "valor": [10.0, None]}))
        app = DataCleanerApp(page, session=session)

        self.assertTrue(app.table_card_view.visible)
        self.assertTrue(app.nulls_badge.visible)
        self.assertEqual(app.nulls_badge.content.value, "2")
        self.assertEqual(app.data_table.rows[1].cells[0].content.value, "—")
        self.assertEqual(app.data_table.rows[1].cells[1].content.value, "—")

    def test_modals_apply_changes_through_session_without_direct_mutation(self):
        page = FakePage()
        session = DataSession()
        session.set_data(pd.DataFrame({"nome": ["  São Paulo "], "nota": [None]}))
        app = DataCleanerApp(page, session=session)

        app.open_standardize_dialog(None)
        std_dialog = page.dialogs[-1]
        std_apply_btn = std_dialog.actions[1]
        std_apply_btn.on_click(None)
        self.assertEqual(session.data["nome"].iloc[0], "sao paulo")
        self.assertFalse(std_dialog.open)

        app.open_rename_dialog(None)
        rename_dialog = page.dialogs[-1]
        rename_dialog.content.controls[1].value = "cidade"
        rename_dialog.actions[1].on_click(None)
        self.assertEqual(session.columns, ["cidade", "nota"])
        self.assertFalse(rename_dialog.open)

        app.open_fill_na_dialog(None)
        fill_dialog = page.dialogs[-1]
        fill_dialog.content.controls[1].value = "10"
        fill_dialog.actions[1].on_click(None)
        self.assertEqual(session.data["nota"].iloc[0], 10)
        self.assertFalse(fill_dialog.open)

    def test_actions_without_loaded_file_show_feedback(self):
        page = FakePage()
        app = DataCleanerApp(page)

        app.remove_duplicates(None)
        app.open_standardize_dialog(None)
        app.open_rename_dialog(None)
        app.open_fill_na_dialog(None)
        app.open_standardization_check_dialog(None)
        app.open_columns_dialog(None)
        asyncio.run(app.save_file(None))

        self.assertEqual(len(page.dialogs), 0)
        self.assertEqual(len(page.overlay), 1)

    def test_native_flet_file_picker_registers_on_services_and_loads_saves(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            src_csv = Path(tmp_dir) / "entrada.csv"
            out_csv = Path(tmp_dir) / "saida.csv"
            pd.DataFrame({"nome": ["Ana"], "valor": [42]}).to_csv(src_csv, index=False)

            page = FakePage()
            app = DataCleanerApp(page)
            self.assertIn(app.file_picker, page.services)

            async def fake_pick_files(**kwargs):
                return [ft.FilePickerFile(id=1, name="entrada.csv", path=str(src_csv), size=20)]

            async def fake_save_file(**kwargs):
                return str(out_csv)

            app.file_picker.pick_files = fake_pick_files
            app.file_picker.save_file = fake_save_file

            asyncio.run(app.pick_file(None))
            self.assertTrue(app.table_card_view.visible)
            self.assertEqual(app.file_badge_text.value, "entrada.csv")

            asyncio.run(app.save_file(None))
            self.assertTrue(out_csv.exists())

    def test_theme_toggle_sidebar_collapse_and_mouse_drag_resize(self):
        page = FakePage()
        session = DataSession()
        session.set_data(pd.DataFrame({
            "cliente": ["  ana paula ", "João Silva"],
            "cidade": ["rio de janeiro", "Recife"],
            "estado": ["rj", "pe"],
        }))
        app = DataCleanerApp(page, session=session)

        # Tema claro -> escuro -> claro preservando dados
        self.assertFalse(app.is_dark_mode)
        app.toggle_theme()
        self.assertTrue(app.is_dark_mode)
        self.assertEqual(page.theme_mode, ft.ThemeMode.DARK)
        self.assertEqual(len(app.data_table.rows), 2)

        # Recolher e expandir sidebar retrátil
        app.toggle_sidebar()
        self.assertTrue(app.sidebar_collapsed)
        self.assertEqual(app.sidebar_container.width, 56)
        self.assertFalse(app.sidebar_expanded_content.visible)
        self.assertTrue(app.sidebar_collapsed_content.visible)

        app.toggle_sidebar()
        self.assertFalse(app.sidebar_collapsed)
        self.assertEqual(app.sidebar_container.width, app.sidebar_width)

        # Redimensionamento por arraste da tabela + reset 100%
        app._drag_last_update = 0.0
        drag_evt = type("E", (), {"local_delta": type("D", (), {"x": -80, "y": -50})()})()
        app._on_table_drag_resize(drag_evt)
        self.assertIsNotNone(app.custom_table_width)
        self.assertFalse(app.table_card_view.expand)
        self.assertTrue(app.reset_size_button.visible)

        app.reset_table_size()
        self.assertIsNone(app.custom_table_width)
        self.assertTrue(app.table_card_view.expand)
        self.assertFalse(app.reset_size_button.visible)

    def test_standardization_check_modal_and_columns_modeling(self):
        page = FakePage()
        session = DataSession()
        session.set_data(pd.DataFrame({
            "cliente": ["  ana paula ", "carlos"],
            "cidade": ["rio de janeiro", "curitiba"],
            "estado": ["rj", "pr"],
        }))
        app = DataCleanerApp(page, session=session)

        # Badge de erros de padrão ativo antes da correção
        self.assertTrue(app.std_issues_badge.visible)

        app.open_standardization_check_dialog(None)
        check_dialog = page.dialogs[-1]
        check_dialog.actions[1].on_click(None)
        self.assertFalse(check_dialog.open)
        self.assertEqual(list(session.data["cliente"]), ["Ana Paula", "Carlos"])
        self.assertEqual(list(session.data["estado"]), ["RJ", "PR"])
        self.assertFalse(app.std_issues_badge.visible)

        # Densidade e modelagem de colunas
        app.toggle_density()
        self.assertTrue(app.compact_density)
        self.assertEqual(app.data_table.data_row_min_height, 26)

        app.open_columns_dialog(None)
        cols_dialog = page.dialogs[-1]
        cols_dialog.actions[2].on_click(None)  # Aplicar na base
        self.assertFalse(cols_dialog.open)

    def test_dropzone_paste_bytes_and_horizontal_summary_visibility(self):
        page = FakePage()
        app = DataCleanerApp(page)
        self.assertTrue(app.summary_strip_view.visible)
        self.assertFalse(app.table_card_view.visible)

        csv_bytes = b"nome,valor\nana,10\nana,10\n"
        pasted = type("Pasted", (), {"name": "teste.csv", "bytes": csv_bytes})()
        paste_event = type("Evt", (), {"files": [pasted]})()

        app._on_dropzone_paste_files(paste_event)
        self.assertTrue(app.table_card_view.visible)
        self.assertFalse(app.empty_state_view.visible)
        self.assertEqual(app.file_badge_text.value, "teste.csv")
        self.assertEqual(app.metric_rows_text.value, "2")
        self.assertEqual(app.metric_dups_text.value, "1")
        self.assertEqual(app.metric_std_text.value, "2")

    def test_sidebar_can_be_dragged_both_expanded_and_collapsed(self):
        page = FakePage()
        app = DataCleanerApp(page)

        # Arrasta para esquerda estando expandida -> retrai automaticamente
        app._on_sidebar_drag_start(None)
        app._drag_last_update = 0.0
        app._on_sidebar_drag(type("E", (), {"local_delta": type("D", (), {"x": -140})()})())
        self.assertTrue(app.sidebar_collapsed)
        self.assertEqual(app.sidebar_container.width, 56)

        # Arrasta para direita estando retraída -> expande suavemente
        app._on_sidebar_drag_start(None)
        app._drag_last_update = 0.0
        app._on_sidebar_drag(type("E", (), {"local_delta": type("D", (), {"x": 140})()})())
        self.assertFalse(app.sidebar_collapsed)
        self.assertGreaterEqual(app.sidebar_container.width, 188)

    def test_table_first_auto_collapse_and_lazy_rows_enabled(self):
        page = FakePage()
        app = DataCleanerApp(page)
        self.assertTrue(app.data_table.build_rows_on_demand)
        self.assertEqual(app.page_size, 50)
        self.assertFalse(app.sidebar_collapsed)

        csv_bytes = b"nome,valor\nAna,10\n"
        app.load_file_bytes("base.csv", csv_bytes)
        self.assertTrue(app.sidebar_collapsed)
        self.assertEqual(app.sidebar_container.width, 56)

    def test_theme_colors_never_use_css_8_digit_hex_and_dropzone_event_loads_file(self):
        import os
        import paleta

        for theme in (paleta.LIGHT_THEME, paleta.DARK_THEME):
            for key, val in theme.items():
                if isinstance(val, str) and val.startswith("#") and "," not in val:
                    self.assertEqual(len(val), 7, f"Cor inválida para Flutter em {key}: {val}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "drop.csv"
            pd.DataFrame({"nome": ["Ana"], "nota": [9]}).to_csv(csv_path, index=False)

            os.environ["DATAPOLISHER_ENABLE_DROPZONE"] = "1"
            try:
                page = FakePage()
                app = DataCleanerApp(page)
                dropped = type("F", (), {"name": "drop.csv", "path": str(csv_path)})()
                app._on_dropzone_dropped(type("Evt", (), {"files": [dropped]})())
                self.assertTrue(app.table_card_view.visible)
                self.assertEqual(app.file_badge_text.value, "drop.csv")
            finally:
                os.environ.pop("DATAPOLISHER_ENABLE_DROPZONE", None)


if __name__ == "__main__":
    unittest.main()
