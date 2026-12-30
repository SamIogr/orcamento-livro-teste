"""Correção de valores pela inflação (Capítulo 25).

A conta é toda em Decimal, como o resto do projeto. Os índices vêm de uma
porta (FonteDeIndices): o serviço não sabe se eles chegam do Banco Central,
de um arquivo ou de um teste.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

from orcamento.aplicacao.portas import RepositorioOrcamentos
from orcamento.dominio.modelos import CENTAVO

CEM = Decimal(100)


@dataclass(frozen=True)
class IndiceMensal:
    """A variação de um índice num mês, em porcentagem (0.16 quer dizer 0,16%)."""

    mes: date  # sempre o dia 1 do mês
    variacao: Decimal


class FonteDeIndices(Protocol):
    """Porta de saída: de onde vêm as variações mensais da inflação."""

    def variacoes(self, inicio: date, fim: date) -> list[IndiceMensal]: ...


@dataclass(frozen=True)
class Correcao:
    numero: int
    data: date
    original: Decimal
    corrigido: Decimal
    fator: Decimal
    primeiro_mes: date | None
    ultimo_mes: date | None


def fator_acumulado(indices: list[IndiceMensal]) -> Decimal:
    """Multiplica (1 + variação/100) de cada mês. Sem meses, o fator é 1."""
    fator = Decimal(1)
    for indice in indices:
        fator *= 1 + indice.variacao / CEM
    return fator


def corrigir(valor: Decimal, indices: list[IndiceMensal]) -> Decimal:
    """O valor corrigido, arredondado para centavos só no fim da conta."""
    return (valor * fator_acumulado(indices)).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def mes_seguinte(dia: date) -> date:
    return date(dia.year + dia.month // 12, dia.month % 12 + 1, 1)


class ServicoDeCorrecao:
    def __init__(self, orcamentos: RepositorioOrcamentos, fonte: FonteDeIndices) -> None:
        self._orcamentos = orcamentos
        self._fonte = fonte

    def corrigir_orcamento(self, numero: int, hoje: date) -> Correcao | None:
        """Corrige o valor final pelos meses seguintes ao do orçamento até hoje.

        O mês do próprio orçamento fica de fora: o preço já era o daquele mês.
        Os meses que o índice ainda não publicou também ficam de fora.
        """
        registro = self._orcamentos.buscar(numero)
        if registro is None:
            return None
        inicio = mes_seguinte(registro.data.date())
        indices: list[IndiceMensal] = []
        if inicio <= hoje:  # um orçamento deste mês ainda não tem o que corrigir
            indices = [i for i in self._fonte.variacoes(inicio, hoje) if inicio <= i.mes <= hoje]
        indices.sort(key=lambda indice: indice.mes)
        return Correcao(
            numero=numero,
            data=registro.data.date(),
            original=registro.valor_final,
            corrigido=corrigir(registro.valor_final, indices),
            fator=fator_acumulado(indices),
            primeiro_mes=indices[0].mes if indices else None,
            ultimo_mes=indices[-1].mes if indices else None,
        )
