# DataPolisher

![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![Flet](https://img.shields.io/badge/GUI-Flet-darkblue.svg)
![Pandas](https://img.shields.io/badge/Data-Pandas-150458.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

O **DataPolisher Studio** é uma aplicação desktop moderna construída com **Flet** e **Pandas** para simplificar a higienização e o tratamento visual de bases de dados (*Data Cleaning*), com foco total na tabela e sem exigir scripts complexos.

---

## Funcionalidades Atuais

### Higienização e Checagem de Dados
* **Leitura e Exportação:** carregamento de arquivos `CSV`, `Excel` (`.xlsx` / `.xls`), `ODS` e `JSON`, com exportação para `CSV` e `Excel`.
* **Verificador de Nomes e Padronização:** detecta automaticamente erros de capitalização e espaçamento em nomes próprios, cidades, siglas de estados (UF) e categorias, exibindo prévia *antes → depois* e corrigindo com 1 clique.
* **Remoção de Duplicatas:** eliminação de registros duplicados com contagem imediata.
* **Preenchimento de Nulos:** preenchimento de valores ausentes (`NaN`) em uma coluna específica ou em toda a base, preservando a tipagem das colunas numéricas e textuais.
* **Padronização Textual:** normalização de strings para minúsculas, maiúsculas ou título, removendo acentos, quebras de linha e espaços extras.
* **Modelagem e Renomeação de Colunas:** ocultar, reordenar, filtrar definitivamente ou renomear colunas com validação.
* **Histórico (*Undo*):** desfaz alterações recentes com histórico limitado em memória (até 20 ações).

### Interface e Fluidez (Flet)
* **Temas Claro e Escuro:** alternância instantânea entre Modo Claro e Modo Escuro com alto contraste e paletas sóbrias.
* **Menu Lateral Responsivo em Glassmorphism:** painel flutuante com cantos arredondados, retrátil (recolhe automaticamente para um trilho compacto de ícones ao abrir uma base) e redimensionável por arraste em ambos os estados.
* **Foco Total na Tabela (60+ FPS):** renderização sob demanda (`build_rows_on_demand`), busca rápida, ordenação clicando no cabeçalho, densidade (`Compacta` / `Confortável`), paginação (`25 / 50 / 100 / 250` linhas), redimensionamento por arraste e faixa horizontal fixa de resumo da base.

---

## Arquitetura do Projeto

O projeto separa interface gráfica, estado da sessão, entrada/saída de arquivos e regras puras de limpeza:

```text
DataPolisher/
├── .github/workflows/
│   └── Windowsbuild.yml    # CI: testes automatizados e build portátil via Flet
├── assets/                 # Ícones e recursos visuais
├── src/                    # Código-fonte
│   ├── main.py             # Ponto de entrada e configuração da janela Flet
│   ├── interface.py        # Camada de visualização principal (DataCleanerApp)
│   ├── modals.py           # Diálogos modais desacoplados e temáticos
│   ├── state.py            # Sessão de dados (DataSession), paginação e Undo
│   ├── data_io.py          # Leitura/gravação de arquivos (caminho e bytes)
│   ├── cleaner.py          # Funções puras de higienização e validação (Pandas)
│   └── paleta.py           # Sistema de temas Claro e Escuro
├── tests/
│   └── test_standardize.py # Testes unitários de cleaner, data_io, state e UI Flet
├── pyproject.toml          # Metadados e configuração do Flet Build portátil
├── requirements.txt        # Dependências Python
└── README.md               # Documentação do projeto
```

---

## Como Executar Localmente

```bash
git clone https://github.com/Lucas1362/DataPolisher.git
cd DataPolisher
pip install -r requirements.txt
python src/main.py
```

## Como Executar os Testes

```bash
python -m unittest discover -s tests -v
```

## Como Gerar o Executável Portátil (Windows)

```bash
pip install flet-cli
flet build windows --project datapolisher --product "DataPolisher Studio"
```

---

## Licença

Distribuído sob a licença MIT. Veja o arquivo [LICENSE](LICENSE) para mais informações.
