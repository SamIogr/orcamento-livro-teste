"""O núcleo do Calculador de Orçamento: as regras do negócio (Capítulos 14 e 18).

Este módulo não sabe que existem terminal, página web, API ou banco de dados.
Ele só importa a biblioteca padrão do Python. Por isso, qualquer parte do
sistema pode usá-lo, e ele pode ser testado em milissegundos.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

CENTAVO = Decimal("0.01")
LIMITE_DESCONTO = Decimal("200.00")
TAXA_DESCONTO = Decimal("0.10")
QUANTIDADE_MAXIMA = 10_000
TAMANHO_MAXIMO_NOME = 40
ITENS_MAXIMOS = 50


class PoliticaDesconto(Protocol):
    """Contrato que qualquer política de desconto deve cumprir (Capítulo 14)."""

    def calcular(self, subtotal: Decimal) -> Decimal: ...


class DescontoPadrao:
    """A regra do livro: 10% acima de R$ 200,00, arredondado "metade para cima"."""

    def calcular(self, subtotal: Decimal) -> Decimal:
        if subtotal > LIMITE_DESCONTO:
            return (subtotal * TAXA_DESCONTO).quantize(CENTAVO, rounding=ROUND_HALF_UP)
        return Decimal("0.00")


class Item:
    """Um produto com nome, preço unitário exato e quantidade validada."""

    def __init__(self, nome: str, preco: Decimal, quantidade: int) -> None:
        nome_limpo = nome.strip()
        if not 1 <= len(nome_limpo) <= TAMANHO_MAXIMO_NOME:
            raise ValueError(f"O nome do produto deve ter de 1 a {TAMANHO_MAXIMO_NOME} caracteres.")
        if preco < 0 or preco != preco.quantize(CENTAVO):
            raise ValueError("O preço deve ser positivo e ter no máximo 2 casas decimais.")
        if not 1 <= quantidade <= QUANTIDADE_MAXIMA:
            raise ValueError(f"A quantidade deve ficar entre 1 e {QUANTIDADE_MAXIMA}.")
        self._nome = nome_limpo
        self._preco = preco
        self._quantidade = quantidade

    @property
    def nome(self) -> str:
        return self._nome

    @property
    def preco(self) -> Decimal:
        return self._preco

    @property
    def quantidade(self) -> int:
        return self._quantidade

    @property
    def total(self) -> Decimal:
        return self._preco * self._quantidade

    def __repr__(self) -> str:
        return f"Item({self._nome!r}, Decimal('{self._preco}'), {self._quantidade})"

    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Item):
            return NotImplemented
        return (self._nome, self._preco, self._quantidade) == (
            outro._nome,
            outro._preco,
            outro._quantidade,
        )


class Orcamento:
    """Agrupa itens e calcula os totais com uma política de desconto."""

    def __init__(self, politica_desconto: PoliticaDesconto | None = None) -> None:
        self._itens: list[Item] = []
        self._politica = politica_desconto or DescontoPadrao()

    def adicionar(self, item: Item) -> None:
        if len(self._itens) >= ITENS_MAXIMOS:
            raise ValueError(f"O orçamento já tem {ITENS_MAXIMOS} produtos.")
        self._itens.append(item)

    @property
    def itens(self) -> tuple[Item, ...]:
        """Uma tupla, que não pode ser alterada: protege a lista interna."""
        return tuple(self._itens)

    @property
    def unidades(self) -> int:
        return sum(item.quantidade for item in self._itens)

    @property
    def subtotal(self) -> Decimal:
        return sum((item.total for item in self._itens), Decimal("0.00"))

    @property
    def desconto(self) -> Decimal:
        return self._politica.calcular(self.subtotal)

    @property
    def valor_final(self) -> Decimal:
        return self.subtotal - self.desconto
