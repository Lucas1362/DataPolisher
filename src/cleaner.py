"""Módulo de utilidades para padronização e limpeza de dados.

Este arquivo concentra as funções de processamento de DataFrame que
são reutilizadas pela interface gráfica. O objetivo é manter a lógica
seca, testável e independente da camada visual.
"""

import re
import unicodedata

import pandas as pd

LOWERCASE_CONNECTORS = {"de", "da", "do", "dos", "das", "e", "em", "para", "com"}
UPPERCASE_ACRONYMS = {"LTDA", "ME", "EPP", "SA", "USB", "VIP", "PME", "CPF", "CNPJ", "TI", "RH", "BI", "CRM", "ERP"}
STATE_COLUMN_HINTS = {"uf", "estado", "sigla_estado", "sigla_uf"}
CODE_PATTERN = re.compile(r"^[A-Z]{2,5}-\d+$")


def standardize_text(value, case="lower"):
    """Padroniza um valor textual, removendo acentos e espaços extras.

    Funcionalidade principal: tornar registros textuais consistentes antes
    de salvar ou comparar dados, por exemplo nomes, cidades e textos livres.
    """
    if pd.isna(value):
        return value

    text = str(value).strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("\n", " ").replace("\r", " ")
    text = " ".join(text.split())

    if case == "upper":
        return text.upper()
    if case == "title":
        return text.title()
    return text.lower()


def standardize_dataframe(data, column=None, case="lower"):
    """Padroniza textos de uma coluna ou de todas as colunas textuais do DataFrame.

    Quando `column` for informado, aplica a regra somente naquela coluna.
    Caso contrário, percorre as colunas de texto do DataFrame e faz a
    padronização em lote.
    """
    result = data.copy()

    if column is not None:
        if column not in result.columns:
            raise ValueError(f"Coluna '{column}' não encontrada.")

        result[column] = result[column].map(
            lambda value: standardize_text(value, case=case) if isinstance(value, str) else value
        )
        return result

    for col in result.columns:
        if pd.api.types.is_object_dtype(result[col]) or pd.api.types.is_string_dtype(result[col]):
            result[col] = result[col].map(
                lambda value: standardize_text(value, case=case) if isinstance(value, str) else value
            )

    return result


def remove_duplicates(data):
    """Remove linhas duplicadas do DataFrame."""
    return data.drop_duplicates()


def parse_fill_value(raw_value):
    """Converte texto digitado pelo usuário para int/float quando aplicável."""
    if not isinstance(raw_value, str):
        return raw_value

    cleaned = raw_value.strip()
    if not cleaned:
        raise ValueError("Informe um valor para preencher os nulos.")

    try:
        return float(cleaned) if "." in cleaned else int(cleaned)
    except ValueError:
        return cleaned


def fill_na_intelligent(data, valor, coluna=None):
    """Preenche valores ausentes preservando a tipagem das colunas."""
    data_limpo = data.copy()

    if coluna and coluna.strip() != "":
        if coluna not in data_limpo.columns:
            raise ValueError(f"Coluna '{coluna}' não encontrada.")
        serie = data_limpo[coluna]
        if isinstance(valor, str) and pd.api.types.is_numeric_dtype(serie):
            data_limpo[coluna] = serie.astype(object).fillna(valor)
        elif not isinstance(valor, str) and pd.api.types.is_string_dtype(serie) and not pd.api.types.is_object_dtype(serie):
            data_limpo[coluna] = serie.astype(object).fillna(valor)
        else:
            data_limpo[coluna] = serie.fillna(valor)
        return data_limpo

    is_string_value = isinstance(valor, str)
    for col in data_limpo.columns:
        serie = data_limpo[col]
        if is_string_value:
            if not pd.api.types.is_numeric_dtype(serie):
                data_limpo[col] = serie.fillna(valor)
        else:
            if pd.api.types.is_numeric_dtype(serie) or pd.api.types.is_object_dtype(serie):
                data_limpo[col] = serie.fillna(valor)

    return data_limpo


def rename_column(data, old_name, new_name):
    """Renomeia uma coluna validando existência e duplicidade."""
    if old_name not in data.columns:
        raise ValueError(f"Coluna '{old_name}' não encontrada.")

    cleaned_name = str(new_name).strip() if new_name is not None else ""
    if not cleaned_name:
        raise ValueError("O novo nome da coluna não pode estar vazio.")
    if cleaned_name in data.columns:
        raise ValueError(f"Já existe uma coluna chamada '{cleaned_name}'.")

    return data.rename(columns={old_name: cleaned_name})


def filter_column(data, column_name):
    """Filtra o DataFrame para manter apenas uma coluna específica."""
    if column_name not in data.columns:
        raise ValueError(f"Coluna '{column_name}' não encontrada.")
    return data[[column_name]].copy()


def delete_column(data, column_name):
    """Remove uma coluna específica do DataFrame."""
    if column_name not in data.columns:
        raise ValueError(f"Coluna '{column_name}' não encontrada.")
    return data.drop(columns=[column_name])


def select_and_order_columns(data, columns):
    """Mantém apenas as colunas escolhidas, na ordem especificada."""
    if not columns:
        raise ValueError("Selecione pelo menos uma coluna para manter na tabela.")

    missing = [col for col in columns if col not in data.columns]
    if missing:
        raise ValueError(f"Colunas não encontradas: {', '.join(missing)}.")

    # Remove duplicatas preservando a ordem solicitada
    ordered = list(dict.fromkeys(columns))
    return data[ordered].copy()


def sort_dataframe(data, column, ascending=True):
    """Ordena o DataFrame por uma coluna mantendo valores ausentes ao final."""
    if column not in data.columns:
        raise ValueError(f"Coluna '{column}' não encontrada.")
    return data.sort_values(by=column, ascending=ascending, na_position="last", kind="mergesort")


def _is_state_column(column_name, series) -> bool:
    name_norm = str(column_name).strip().lower()
    if name_norm in STATE_COLUMN_HINTS:
        return True
    non_null = [str(v).strip() for v in series.dropna().head(30) if isinstance(v, str) and str(v).strip()]
    return bool(non_null) and all(len(v) == 2 and v.isalpha() for v in non_null)


def format_proper_name(value, is_state_code: bool = False):
    """Normaliza espaços extras e aplica capitalização inteligente de nomes/termos.

    - Siglas de estado (ex.: 'rj', ' sp ') -> 'RJ', 'SP'.
    - Códigos como 'PED-1001' ou 'SKU-201' são mantidos intactos.
    - Nomes próprios, cidades e categorias -> inicial maiúscula preservando conectivos PT-BR
      (ex.: '  rio  de janeiro ' -> 'Rio de Janeiro').
    """
    if pd.isna(value) or not isinstance(value, str):
        return value

    cleaned = " ".join(value.replace("\n", " ").replace("\r", " ").split())
    if not cleaned:
        return cleaned

    if CODE_PATTERN.match(cleaned):
        return cleaned

    if is_state_code and len(cleaned) == 2 and cleaned.isalpha():
        return cleaned.upper()

    words = cleaned.split(" ")
    all_upper = cleaned.isupper()
    formatted_words = []
    for idx, word in enumerate(words):
        if word.isdigit():
            formatted_words.append(word)
            continue
        upper_word = word.upper()
        # Preserva siglas conhecidas (USB, VIP, LTDA...) ou siglas curtas em frases mistas
        if upper_word in UPPERCASE_ACRONYMS or (
            not all_upper and len(word) <= 3 and word.isupper() and word.isalpha() and len(words) > 1
        ):
            formatted_words.append(upper_word)
            continue

        lower_word = word.lower()
        if idx > 0 and lower_word in LOWERCASE_CONNECTORS:
            formatted_words.append(lower_word)
        else:
            formatted_words.append(lower_word[:1].upper() + lower_word[1:])

    return " ".join(formatted_words)


def detect_standardization_issues(data):
    """Analisa colunas textuais e retorna relatório de erros de padronização.

    Retorna dicionário com:
      - total_issues: total de células fora do padrão
      - columns: lista de dicts {column, count, is_state, samples: [(antes, depois), ...]}
    """
    report_columns = []
    total_issues = 0

    for col in data.columns:
        serie = data[col]
        if not (pd.api.types.is_object_dtype(serie) or pd.api.types.is_string_dtype(serie)):
            continue

        is_state = _is_state_column(col, serie)
        issues_in_col = 0
        samples = []

        for val in serie:
            if not isinstance(val, str):
                continue
            expected = format_proper_name(val, is_state_code=is_state)
            if val != expected:
                issues_in_col += 1
                if len(samples) < 3 and (val, expected) not in samples:
                    samples.append((val, expected))

        if issues_in_col > 0:
            total_issues += issues_in_col
            report_columns.append({
                "column": str(col),
                "count": issues_in_col,
                "is_state": is_state,
                "samples": samples,
            })

    return {
        "total_issues": total_issues,
        "columns": report_columns,
    }


def fix_standardization_issues(data, columns=None):
    """Corrige erros de capitalização e espaçamento nas colunas textuais selecionadas."""
    result = data.copy()
    target_cols = list(columns) if columns is not None else list(result.columns)

    for col in target_cols:
        if col not in result.columns:
            raise ValueError(f"Coluna '{col}' não encontrada.")
        serie = result[col]
        if not (pd.api.types.is_object_dtype(serie) or pd.api.types.is_string_dtype(serie)):
            continue
        is_state = _is_state_column(col, serie)
        result[col] = serie.map(
            lambda value: format_proper_name(value, is_state_code=is_state)
            if isinstance(value, str)
            else value
        )

    return result