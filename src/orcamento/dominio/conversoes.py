"""Conversão do texto digitado pela pessoa em valores do domínio (Capítulos 5 e 15).

O terminal usa estas funções. A API não precisa delas: lá, quem converte o
JSON é a Pydantic.
"""

from decimal import Decimal

from orcamento.dominio.modelos import QUANTIDADE_MAXIMA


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
