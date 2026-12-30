"""Gerenciamento de estado da sessão de dados e histórico de desfazer."""

from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import pandas as pd

import cleaner
import data_io


class DataSession:
    """Centraliza o DataFrame ativo, histórico limitado de Undo e operações."""

    def __init__(self, max_history: int = 20):
        self._data: Optional[pd.DataFrame] = None
        self._history: List[pd.DataFrame] = []
        self._max_history = max(1, max_history)
        self.current_file_path: Optional[str] = None

    @property
    def data(self) -> Optional[pd.DataFrame]:
        return self._data

    @property
    def history(self) -> List[pd.DataFrame]:
        return self._history

    @property
    def has_data(self) -> bool:
        return self._data is not None

    @property
    def can_undo(self) -> bool:
        return len(self._history) > 0

    @property
    def columns(self) -> List[str]:
        if self._data is None:
            return []
        return list(self._data.columns)

    def _require_data(self) -> pd.DataFrame:
        if self._data is None:
            raise ValueError("Carregue um arquivo primeiro.")
        return self._data

    def _push_history(self) -> None:
        if self._data is None:
            return
        self._history.append(self._data.copy())
        if len(self._history) > self._max_history:
            del self._history[0]

    def set_data(self, dataframe: pd.DataFrame, file_path: Optional[str] = None) -> pd.DataFrame:
        self._data = dataframe.copy()
        self._history.clear()
        self.current_file_path = file_path
        return self._data

    def load_file(self, file_path: str) -> pd.DataFrame:
        loaded = data_io.load_dataframe(file_path)
        return self.set_data(loaded, file_path=file_path)

    def load_file_bytes(self, file_name: str, raw_bytes: bytes) -> pd.DataFrame:
        loaded = data_io.load_dataframe_from_bytes(file_name, raw_bytes)
        return self.set_data(loaded, file_path=file_name)

    def save_file(self, file_path: str) -> None:
        data = self._require_data()
        data_io.save_dataframe(data, file_path)

    def preview(self, limit: int = 100) -> Optional[pd.DataFrame]:
        if self._data is None:
            return None
        return self._data.head(limit)

    def preview_table(
        self,
        limit: int = 100,
        offset: int = 0,
        search_query: str = "",
        visible_columns: Optional[List[str]] = None,
        sort_column: Optional[str] = None,
        sort_ascending: bool = True,
    ) -> Tuple[List[str], List[List[Optional[str]]], int]:
        """Retorna (colunas, linhas_da_pagina, total_filtrado) para visualização paginada."""
        if self._data is None:
            return [], [], 0

        view_df = self._data
        if visible_columns:
            valid_cols = [col for col in visible_columns if col in view_df.columns]
            if valid_cols:
                view_df = view_df[valid_cols]

        query = (search_query or "").strip().lower()
        if query:
            mask = pd.Series(False, index=view_df.index)
            for col in view_df.columns:
                col_matches = (
                    view_df[col]
                    .fillna("")
                    .astype(str)
                    .str.lower()
                    .str.contains(query, regex=False)
                )
                mask = mask | col_matches
            view_df = view_df[mask]

        if sort_column and sort_column in view_df.columns:
            try:
                view_df = cleaner.sort_dataframe(view_df, sort_column, ascending=sort_ascending)
            except TypeError:
                # Fallback seguro para colunas com tipos mistos
                order = (
                    view_df[sort_column]
                    .fillna("")
                    .astype(str)
                    .sort_values(ascending=sort_ascending, kind="mergesort")
                    .index
                )
                view_df = view_df.loc[order]

        total_filtered = int(len(view_df))
        safe_offset = max(0, offset)
        page_df = view_df.iloc[safe_offset : safe_offset + max(1, limit)]

        columns = [str(col) for col in page_df.columns]
        rows = [
            [None if pd.isna(val) else str(val) for val in row]
            for row in page_df.itertuples(index=False, name=None)
        ]
        return columns, rows, total_filtered

    def summary(self) -> Dict[str, Union[int, Optional[str]]]:
        """Retorna métricas resumidas da base ativa para a interface."""
        if self._data is None:
            return {
                "rows": 0,
                "columns": 0,
                "nulls": 0,
                "duplicates": 0,
                "standardization_issues": 0,
                "history_count": len(self._history),
                "file_name": None,
            }

        file_name = (
            Path(self.current_file_path).name
            if self.current_file_path
            else "Base em memória"
        )
        std_report = cleaner.detect_standardization_issues(self._data)
        return {
            "rows": int(len(self._data)),
            "columns": int(len(self._data.columns)),
            "nulls": int(self._data.isna().sum().sum()),
            "duplicates": int(self._data.duplicated().sum()),
            "standardization_issues": int(std_report["total_issues"]),
            "history_count": len(self._history),
            "file_name": file_name,
        }

    def check_standardization(self) -> Dict:
        data = self._require_data()
        return cleaner.detect_standardization_issues(data)

    def fix_standardization(self, columns: Optional[List[str]] = None) -> int:
        data = self._require_data()
        before_report = cleaner.detect_standardization_issues(data)
        cleaned = cleaner.fix_standardization_issues(data, columns=columns)
        after_report = cleaner.detect_standardization_issues(cleaned)
        fixed = max(0, before_report["total_issues"] - after_report["total_issues"])
        if fixed > 0:
            self._push_history()
            self._data = cleaned
        return fixed

    def remove_duplicates(self) -> int:
        data = self._require_data()
        original_len = len(data)
        cleaned = cleaner.remove_duplicates(data)
        removed = original_len - len(cleaned)
        if removed > 0:
            self._push_history()
            self._data = cleaned
        return removed

    def fill_na(self, raw_value, column: Optional[str] = None) -> pd.DataFrame:
        data = self._require_data()
        parsed_value = cleaner.parse_fill_value(raw_value)
        cleaned = cleaner.fill_na_intelligent(data, parsed_value, column)
        self._push_history()
        self._data = cleaned
        return self._data

    def standardize(self, column: Optional[str] = None, case: str = "lower") -> pd.DataFrame:
        data = self._require_data()
        cleaned = cleaner.standardize_dataframe(data, column=column, case=case)
        self._push_history()
        self._data = cleaned
        return self._data

    def rename_column(self, old_name: str, new_name: str) -> pd.DataFrame:
        data = self._require_data()
        cleaned = cleaner.rename_column(data, old_name, new_name)
        self._push_history()
        self._data = cleaned
        return self._data

    def filter_column(self, column_name: str) -> pd.DataFrame:
        data = self._require_data()
        cleaned = cleaner.filter_column(data, column_name)
        self._push_history()
        self._data = cleaned
        return self._data

    def delete_column(self, column_name: str) -> pd.DataFrame:
        data = self._require_data()
        cleaned = cleaner.delete_column(data, column_name)
        self._push_history()
        self._data = cleaned
        return self._data

    def apply_column_model(self, columns: List[str]) -> pd.DataFrame:
        data = self._require_data()
        cleaned = cleaner.select_and_order_columns(data, columns)
        self._push_history()
        self._data = cleaned
        return self._data

    def undo(self) -> bool:
        if not self._history:
            return False
        self._data = self._history.pop()
        return True
