"""Testes da correção pela inflação, com uma fonte de índices falsa (sem internet)."""

from datetime import date, datetime
from decimal import Decimal

from orcamento.adaptadores.memoria import RepositorioEmMemoria
from orcamento.aplicacao.correcao import (
    IndiceMensal,
    ServicoDeCorrecao,
    corrigir,
    fator_acumulado,
    mes_seguinte,
)
from orcamento.dominio.modelos import Item, Orcamento

# O IPCA de jan. a out. de 2026, como a API do Banco Central devolveu em 7 dez. 2026.
IPCA_2026 = [
    IndiceMensal(date(2026, mes, 1), Decimal(valor))
    for mes, valor in enumerate(
        ["0.33", "0.70", "0.88", "0.67", "0.58", "0.16", "0.07", "-0.32", "0.82", "0.14"], start=1
    )
]


class FonteFalsa:
    def __init__(self, indices: list[IndiceMensal]) -> None:
        self.indices = indices
        self.pedidos: list[tuple[date, date]] = []

    def variacoes(self, inicio: date, fim: date) -> list[IndiceMensal]:
        self.pedidos.append((inicio, fim))
        return list(reversed(self.indices))  # fora de ordem, de propósito


def servico_com(valor: str, momento: datetime, fonte: FonteFalsa) -> ServicoDeCorrecao:
    repositorio = RepositorioEmMemoria()
    orcamento = Orcamento()
    orcamento.adicionar(Item("Teclado", Decimal(valor), 1))
    repositorio.salvar(orcamento, momento)
    return ServicoDeCorrecao(repositorio, fonte)


def test_sem_meses_o_fator_e_um():
    assert fator_acumulado([]) == 1
    assert corrigir(Decimal("100.00"), []) == Decimal("100.00")


def test_meses_se_multiplicam_e_nao_se_somam():
    dois = [
        IndiceMensal(date(2026, 1, 1), Decimal("10")),
        IndiceMensal(date(2026, 2, 1), Decimal("10")),
    ]
    assert fator_acumulado(dois) == Decimal("1.21")  # 21%, e não 20%


def test_deflacao_reduz_o_valor():
    assert corrigir(
        Decimal("100.00"), [IndiceMensal(date(2026, 8, 1), Decimal("-0.32"))]
    ) == Decimal("99.68")


def test_valor_conferido_com_o_ipca_real():
    assert corrigir(Decimal("591.30"), IPCA_2026) == Decimal("615.52")


def test_mes_seguinte_vira_o_ano():
    assert mes_seguinte(date(2025, 12, 17)) == date(2026, 1, 1)
    assert mes_seguinte(date(2026, 3, 31)) == date(2026, 4, 1)


def test_corrige_a_partir_do_mes_seguinte():
    fonte = FonteFalsa(IPCA_2026)
    # 657,00 com 10% de desconto: valor final de 591,30, o do orçamento nº 1 de teste
    servico = servico_com("657.00", datetime(2025, 12, 17, 10, 0), fonte)
    correcao = servico.corrigir_orcamento(1, date(2026, 12, 7))
    assert correcao is not None
    assert fonte.pedidos == [(date(2026, 1, 1), date(2026, 12, 7))]
    assert correcao.corrigido == Decimal("615.52")
    assert (correcao.primeiro_mes, correcao.ultimo_mes) == (date(2026, 1, 1), date(2026, 10, 1))


def test_ignora_meses_fora_do_periodo():
    fonte = FonteFalsa(IPCA_2026)
    servico = servico_com("100.00", datetime(2026, 9, 5, 10, 0), fonte)
    correcao = servico.corrigir_orcamento(1, date(2026, 12, 7))
    assert correcao is not None
    assert correcao.primeiro_mes == correcao.ultimo_mes == date(2026, 10, 1)
    assert correcao.corrigido == Decimal("100.14")


def test_orcamento_deste_mes_nem_consulta_a_fonte():
    fonte = FonteFalsa(IPCA_2026)
    servico = servico_com("100.00", datetime(2026, 12, 2, 10, 0), fonte)
    correcao = servico.corrigir_orcamento(1, date(2026, 12, 7))
    assert correcao is not None
    assert fonte.pedidos == []
    assert correcao.corrigido == Decimal("100.00")
    assert correcao.primeiro_mes is None


def test_orcamento_inexistente():
    servico = ServicoDeCorrecao(RepositorioEmMemoria(), FonteFalsa([]))
    assert servico.corrigir_orcamento(42, date(2026, 12, 7)) is None
