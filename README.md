# DataPolisher

![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)
![Flet](https://img.shields.io/badge/GUI-Flet-darkblue.svg)
![Pandas](https://img.shields.io/badge/Data-Pandas-150458.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

O **DataPolisher Studio** é uma aplicação desktop moderna projetada para simplificar a etapa mais demorada da Ciência de Dados: a higienização e tratamento de bases de dados (*Data Cleaning*).

Focado na experiência do usuário (UX), ele permite que cientistas de dados, analistas e estudantes preparem seus arquivos de forma visual, sem a necessidade de escrever scripts complexos, mantendo a integridade dos dados e otimizando o tempo de análise.

---

## Funcionalidades em Destaque

### Transformação de Dados
* **Limpeza Inteligente:** preenchimento de valores nulos (`NaN`) com tipagem dinâmica, evitando que colunas numéricas sejam corrompidas.
* **Padronização Textual:** interface dedicada para normalização de strings (minúsculas, maiúsculas, título), removendo acentos e espaços extras.
* **Filtros e Remoções:** remoção de duplicatas com um clique e isolamento de dados via filtros de linha ou coluna.
* **Controle de Estado:** sistema de histórico em memória (*Undo*) que permite desfazer ações destrutivas acidentais.

### Interface e Experiência (UI/UX)
* **Design Responsivo e Moderno:** construído com `Flet`, com controles nativos, feedback de interação e layout adaptável.
* **Navegação Avançada:** tabela de dados estilizada com suporte a rolagem/arraste horizontal nativo no desktop.
* **Personalização Completa:**
  * Menu flutuante animado.
  * Internacionalização nativa (Português e Inglês).
  * Alternância de tema (Modo Claro / Modo Escuro).
  * Escala de fonte dinâmica para acessibilidade.

---

## Arquitetura e Tecnologias

O projeto segue separação de responsabilidades entre regras de negócio e interface:
* **Camada de Dados e Regras de Negócio:** `Python` e `Pandas` (`src/cleaner.py`).
* **Camada de Interface (Desktop UI):** `Flet` (`src/interface.py`).

### Estrutura do Projeto

```text
DataPolisher/
├── assets/                 # Ícones, imagens e recursos visuais
├── data/                   # Bases de exemplo para testes
├── src/                    # Código-fonte
│   ├── main.py             # Ponto de entrada do aplicativo
│   ├── interface.py        # Camada de visualização (Flet)
│   └── cleaner.py          # Camada de lógica e higienização (Pandas)
├── tests/                  # Testes automatizados
├── requirements.txt        # Dependências do Python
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

---

## Licença

Distribuído sob a licença MIT. Veja o arquivo [LICENSE](LICENSE) para mais informações.
