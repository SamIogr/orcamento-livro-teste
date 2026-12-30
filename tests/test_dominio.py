"""Testes do domínio: as regras do negócio, sem banco, sem rede, sem tela."""

from decimal import Decimal

import pytest

from orcamento.dominio.conversoes import converter_preco, converter_quantidade
from orcamento.dominio.modelos import DescontoPadrao, Item, Orcamento


def orcamento_com(*itens: Item) -> Orcamento:
    orcamento = Orcamento()
    for item in itens:
        orcamento.adicionar(item)
    return orcamento


def test_totais_de_um_orcamento():
    orcamento = orcamento_com(
        Item("Teclado", Decimal("120.00"), 2), Item("Mouse", Decimal("50.00"), 1)
    )
    assert orcamento.unidades == 3
    assert orcamento.subtotal == Decimal("290.00")
    assert orcamento.desconto == Decimal("29.00")
    assert orcamento.valor_final == Decimal("261.00")


def test_cabo_hdmi_arredonda_metade_para_cima():
    orcamento = orcamento_com(Item("Cabo HDMI", Decimal("68.55"), 3))
    assert (orcamento.subtotal, orcamento.desconto) == (Decimal("205.65"), Decimal("20.57"))


@pytest.mark.parametrize(
    ("subtotal", "esperado"),
    [
        (Decimal("0.00"), Decimal("0.00")),
        (Decimal("199.99"), Decimal("0.00")),
        (Decimal("200.00"), Decimal("0.00")),  # fronteira exata: NÃO tem desconto
        (Decimal("200.01"), Decimal("20.00")),
        (Decimal("200.05"), Decimal("20.01")),  # 20,005 -> 20,01
    ],
)
def test_fronteiras_do_desconto(subtotal, esperado):
    assert DescontoPadrao().calcular(subtotal) == esperado


@pytest.mark.parametrize(
    ("nome", "preco", "quantidade"),
    [
        ("   ", "10.00", 1),
        ("x" * 41, "10.00", 1),
        ("Cabo", "-1.00", 1),
        ("Cabo", "1.005", 1),
        ("Cabo", "10.00", 0),
        ("Cabo", "10.00", 10_001),
    ],
)
def test_item_invalido_nao_existe(nome, preco, quantidade):
    with pytest.raises(ValueError):
        Item(nome, Decimal(preco), quantidade)


def test_orcamento_aceita_no_maximo_50_produtos():
    orcamento = orcamento_com(*[Item(f"P{n}", Decimal("1.00"), 1) for n in range(50)])
    with pytest.raises(ValueError):
        orcamento.adicionar(Item("Sobrando", Decimal("1.00"), 1))


def test_itens_do_orcamento_nao_podem_ser_trocados_por_fora():
    orcamento = orcamento_com(Item("Mouse", Decimal("50.00"), 1))
    assert isinstance(orcamento.itens, tuple)


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [("75,50", Decimal("75.50")), ("75.50", Decimal("75.50")), ("  100 ", Decimal("100"))],
)
def test_converter_preco_aceita_formatos_validos(entrada, esperado):
    assert converter_preco(entrada) == esperado


@pytest.mark.parametrize("entrada", ["", "abc", "-10", "10,999", "10.5.0", "1.500,00"])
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
