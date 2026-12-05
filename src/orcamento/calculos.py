"""Regras de negócio do Calculador de Orçamento.

Este módulo só faz contas e conversões: nunca usa input() nem print().
Por isso pode ser testado em milissegundos e reaproveitado no terminal,
numa página web ou num aplicativo.

Capítulo 15: as funções ganharam type hints, e o formato do dicionário de
cada item foi declarado com TypedDict. O comportamento não mudou.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

LIMITE_DESCONTO = Decimal("200.00")
TAXA_DESCONTO = Decimal("0.10")
CENTAVO = Decimal("0.01")
QUANTIDADE_MAXIMA = 10_000


class ItemDict(TypedDict):
    """Formato do dicionário de um item: estas três chaves, com estes tipos."""

    nome: str
    preco: Decimal
    quantidade: int


def converter_preco(texto: str) -> Decimal:
    """Converte '75,50' ou '75.50' em Decimal('75.50').

    Aceita só dígitos, com vírgula ou ponto e até 2 casas decimais.
    Lança ValueError com uma mensagem clara se o texto for inválido.
    """
    texto = texto.strip().replace(",", ".")
    parte_inteira, _ponto, centavos = texto.partition(".")
    valido = parte_inteira.isdecimal() and (
        centavos == "" or (centavos.isdecimal() and len(centavos) <= 2)
    )
    if not valido:
        raise ValueError("Preço inválido. Use só números, com vírgula ou ponto e até 2 casas.")
    return Decimal(texto)


def converter_quantidade(texto: str) -> int:
    """Converte '3' em 3. Lança ValueError se não for um inteiro de 1 a QUANTIDADE_MAXIMA."""
    texto = texto.strip()
    if not (texto.isdecimal() and 1 <= int(texto) <= QUANTIDADE_MAXIMA):
        raise ValueError(
            f"Quantidade inválida. Digite um número inteiro de 1 a {QUANTIDADE_MAXIMA}."
        )
    return int(texto)


def calcular_subtotal(itens: list[ItemDict]) -> Decimal:
    """Soma preço x quantidade de todos os itens."""
    subtotal = Decimal("0.00")
    for item in itens:
        subtotal = subtotal + item["preco"] * item["quantidade"]
    return subtotal


def calcular_desconto(subtotal: Decimal) -> Decimal:
    """Devolve 10% do subtotal, em centavos, se ele passar do limite; senão, zero."""
    if subtotal > LIMITE_DESCONTO:
        return (subtotal * TAXA_DESCONTO).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    return Decimal("0.00")


def contar_unidades(itens: list[ItemDict]) -> int:
    """Soma as quantidades de todos os itens."""
    total = 0
    for item in itens:
        total = total + item["quantidade"]
    return total
