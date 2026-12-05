"""Testes das regras de negócio do Calculador de Orçamento (Capítulo 13)."""

from decimal import Decimal

import pytest

from orcamento.calculos import (
    calcular_desconto,
    calcular_subtotal,
    contar_unidades,
    converter_preco,
    converter_quantidade,
)

# --- Camada 🟢: primeiros testes ---


def test_subtotal_soma_todos_os_itens():
    itens = [
        {"nome": "Teclado", "preco": Decimal("120.00"), "quantidade": 2},
        {"nome": "Mouse", "preco": Decimal("50.00"), "quantidade": 1},
    ]
    assert calcular_subtotal(itens) == Decimal("290.00")


def test_desconto_aplicado_acima_de_200():
    assert calcular_desconto(Decimal("250.00")) == Decimal("25.00")


def test_sem_desconto_abaixo_de_200():
    assert calcular_desconto(Decimal("150.00")) == Decimal("0.00")


def test_contar_unidades_soma_quantidades():
    itens = [
        {"nome": "Teclado", "preco": Decimal("120.00"), "quantidade": 2},
        {"nome": "Mouse", "preco": Decimal("50.00"), "quantidade": 1},
    ]
    assert contar_unidades(itens) == 3


# --- Camada 🟡: casos de fronteira, parametrização e erros esperados ---


@pytest.mark.parametrize(
    ("subtotal", "esperado"),
    [
        (Decimal("0.00"), Decimal("0.00")),
        (Decimal("199.99"), Decimal("0.00")),
        (Decimal("200.00"), Decimal("0.00")),  # fronteira exata: NÃO tem desconto
        (Decimal("200.01"), Decimal("20.00")),  # primeiro centavo com desconto
        (Decimal("200.05"), Decimal("20.01")),  # arredondamento ROUND_HALF_UP (20,005 -> 20,01)
    ],
)
def test_fronteiras_do_desconto(subtotal, esperado):
    assert calcular_desconto(subtotal) == esperado


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("75,50", Decimal("75.50")),
        ("75.50", Decimal("75.50")),
        ("  100 ", Decimal("100")),
        ("0,99", Decimal("0.99")),
    ],
)
def test_converter_preco_aceita_formatos_validos(entrada, esperado):
    assert converter_preco(entrada) == esperado


@pytest.mark.parametrize("entrada", ["", "abc", "-10", "10,999", "10.5.0"])
def test_converter_preco_rejeita_entradas_invalidas(entrada):
    with pytest.raises(ValueError):
        converter_preco(entrada)


@pytest.mark.parametrize("entrada", ["0", "-1", "abc", "1.5", "10001"])
def test_converter_quantidade_rejeita_entradas_invalidas(entrada):
    with pytest.raises(ValueError):
        converter_quantidade(entrada)


def test_converter_quantidade_aceita_limites():
    assert converter_quantidade("1") == 1
    assert converter_quantidade("10000") == 10_000
