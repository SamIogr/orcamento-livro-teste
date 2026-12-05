# Calculador de Orçamento

[![CI - Qualidade e Testes](https://github.com/SamIogr/orcamento-livro-teste/actions/workflows/ci.yml/badge.svg)](https://github.com/SamIogr/orcamento-livro-teste/actions/workflows/ci.yml)


Programa de terminal que calcula orçamentos com vários produtos e aplica
**10% de desconto** quando o subtotal passa de **R$ 200,00**.

É o projeto que acompanha o livro *Guia Prático de Programação*.

## Requisitos

- Python 3.11 ou mais recente

## Como instalar

Na pasta do projeto, crie e ative um ambiente virtual e instale o projeto:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
```

No macOS e no Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

## Como usar

```bash
orcamento
```

O programa mostra um menu:

- **1 - Novo orçamento:** digite o nome, o preço e a quantidade de cada produto
  (para terminar, aperte Enter sem digitar o nome). No fim, o programa pergunta
  se você quer salvar o orçamento no histórico.
- **2 - Ver histórico:** lista os orçamentos salvos.
- **3 - Exportar:** gera a planilha `orcamentos.csv`, que abre no Excel e no
  LibreOffice.

## Onde ficam os dados

Por padrão, na pasta `.orcamento`, dentro da sua pasta pessoal:

- `historico.json`: os orçamentos salvos;
- `orcamentos.csv`: a planilha exportada.

Para usar outra pasta, defina a variável de ambiente `ORCAMENTO_DADOS`. Exemplo no PowerShell:

```powershell
$env:ORCAMENTO_DADOS = "C:\\temp\\orcamento-teste"
orcamento
```

## Estrutura

```text
orcamento/
├── pyproject.toml     configuração do projeto e dependências
├── README.md          este arquivo
├── docs/              documentação
├── src/orcamento/     código do programa
└── tests/             testes automáticos (a partir do Capítulo 13)
```

## Licença

MIT. Veja o arquivo [LICENSE](LICENSE).

## Contato

Abra uma issue (Capítulo 10).

## Como rodar os testes

Instale o projeto com as ferramentas de desenvolvimento e rode o `pytest`:

```powershell
python -m pip install -e ".[dev]"
pytest -v
```
