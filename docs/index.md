---
title: Calculador de Orçamento
---

# Calculador de Orçamento

Programa em Python, criado ao longo do livro *Guia Prático de Programação*, para montar orçamentos com vários itens, aplicar desconto automático de 10% acima de R$ 200,00 e guardar o histórico em JSON e CSV.

## Como instalar

Requisitos: Python 3.11 ou superior.

```powershell
git clone https://github.com/SamIogr/orcamento-livro-teste.git
cd orcamento-livro-teste
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

## Como usar

Depois de ativar o ambiente virtual, execute:

```powershell
orcamento
```

O programa permite:

1. Montar um novo orçamento com um ou mais itens.
2. Ver o recibo com total de unidades, subtotal, desconto e valor final.
3. Consultar o histórico salvo em JSON.
4. Exportar relatórios em CSV.

## Regra do desconto

- Subtotais **até R$ 200,00** (inclusive): sem desconto.
- Subtotais **acima de R$ 200,00**: desconto de **10%**, calculado com precisão exata (`Decimal`).

## Versões e novidades

Consulte o [registro de mudanças (CHANGELOG)](https://github.com/SamIogr/orcamento-livro-teste/blob/main/CHANGELOG.md) ou a aba **Releases** do repositório para baixar a versão 1.0.0.
