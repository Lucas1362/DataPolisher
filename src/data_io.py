"""Camada de entrada e saída de arquivos de dados e diálogos do sistema."""

import io
from pathlib import Path

import pandas as pd

SUPPORTED_INPUT_EXTENSIONS = {"csv", "xlsx", "xls", "ods", "json"}
SUPPORTED_OUTPUT_EXTENSIONS = {"csv", "xlsx", "xls"}


class DataIOError(Exception):
    """Erro amigável para falhas de leitura ou gravação de arquivos."""


def _get_extension(file_path: str) -> str:
    return Path(file_path).suffix.lower().lstrip(".")


def load_dataframe(file_path: str) -> pd.DataFrame:
    """Lê um arquivo suportado e retorna um DataFrame não vazio."""
    if not file_path or not str(file_path).strip():
        raise DataIOError("Nenhum arquivo foi selecionado.")

    path_str = str(file_path).strip()
    extension = _get_extension(path_str)
    if extension not in SUPPORTED_INPUT_EXTENSIONS:
        raise DataIOError("Formato não suportado. Use CSV, Excel, ODS ou JSON.")

    try:
        if extension == "csv":
            loaded_data = pd.read_csv(path_str)
        elif extension in ("xlsx", "xls"):
            loaded_data = pd.read_excel(path_str)
        elif extension == "ods":
            loaded_data = pd.read_excel(path_str, engine="odf")
        else:
            loaded_data = pd.read_json(path_str)
    except pd.errors.EmptyDataError as exc:
        raise DataIOError("O arquivo está vazio ou não contém dados.") from exc
    except (OSError, UnicodeDecodeError, ValueError, ImportError) as exc:
        raise DataIOError(
            "Não foi possível ler o arquivo. Ele pode estar corrompido ou inválido."
        ) from exc
    except Exception as exc:
        raise DataIOError(f"Erro ao ler arquivo: {exc}") from exc

    if loaded_data.empty or len(loaded_data.columns) == 0:
        raise DataIOError("O arquivo está vazio ou não contém dados.")

    return loaded_data


def load_dataframe_from_bytes(file_name: str, raw_bytes: bytes) -> pd.DataFrame:
    """Lê um arquivo suportado a partir de bytes em memória (ex.: colar arquivo)."""
    if not file_name or not raw_bytes:
        raise DataIOError("Nenhum arquivo válido foi recebido.")

    extension = _get_extension(file_name)
    if extension not in SUPPORTED_INPUT_EXTENSIONS:
        raise DataIOError("Formato não suportado. Use CSV, Excel, ODS ou JSON.")

    buffer = io.BytesIO(raw_bytes)
    try:
        if extension == "csv":
            loaded_data = pd.read_csv(buffer)
        elif extension in ("xlsx", "xls"):
            loaded_data = pd.read_excel(buffer)
        elif extension == "ods":
            loaded_data = pd.read_excel(buffer, engine="odf")
        else:
            loaded_data = pd.read_json(buffer)
    except pd.errors.EmptyDataError as exc:
        raise DataIOError("O arquivo está vazio ou não contém dados.") from exc
    except (OSError, UnicodeDecodeError, ValueError, ImportError) as exc:
        raise DataIOError(
            "Não foi possível ler o arquivo. Ele pode estar corrompido ou inválido."
        ) from exc
    except Exception as exc:
        raise DataIOError(f"Erro ao ler arquivo: {exc}") from exc

    if loaded_data.empty or len(loaded_data.columns) == 0:
        raise DataIOError("O arquivo está vazio ou não contém dados.")

    return loaded_data


def save_dataframe(data: pd.DataFrame, file_path: str) -> None:
    """Salva o DataFrame em CSV ou Excel."""
    if data is None:
        raise DataIOError("Carregue um arquivo primeiro.")

    if not file_path or not str(file_path).strip():
        raise DataIOError("Nenhum destino foi selecionado.")

    path_str = str(file_path).strip()
    extension = _get_extension(path_str)
    if extension and extension not in SUPPORTED_OUTPUT_EXTENSIONS:
        raise DataIOError("Formato de saída não suportado. Use CSV ou Excel.")

    try:
        if extension in ("xlsx", "xls"):
            data.to_excel(path_str, index=False)
        else:
            data.to_csv(path_str, index=False)
    except Exception as exc:
        raise DataIOError(f"Erro ao salvar arquivo: {exc}") from exc


def pick_open_file_dialog() -> str:
    """Abre o seletor nativo de arquivos do sistema para leitura."""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        return filedialog.askopenfilename(
            title="Selecione o arquivo de dados",
            filetypes=[("Planilhas e Dados", "*.csv *.xlsx *.xls *.ods *.json")],
        )
    finally:
        root.destroy()


def pick_save_file_dialog() -> str:
    """Abre o seletor nativo de arquivos do sistema para salvamento."""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        return filedialog.asksaveasfilename(
            defaultextension=".csv",
            title="Salvar dados limpos",
            initialfile="dados_limpos.csv",
            filetypes=[("CSV", "*.csv"), ("Excel", "*.xlsx")],
        )
    finally:
        root.destroy()
