"""Conferir um resumo escrito por um modelo de linguagem (Capítulo 27).

O resumo vem de fora do programa, como um dado digitado por alguém. O
modelo pode inventar um valor, um prazo ou um link. Antes de mostrar o
resumo, o programa confere tudo o que dá para conferir.
"""

from decimal import Decimal, InvalidOperation

from orcamento.dominio.modelos import Orcamento

TAMANHO_MAXIMO_RESUMO = 300
CARACTERES_DE_VALOR = set("0123456789.,")


def valores_citados(texto: str) -> list[str]:
    """Os valores escritos depois de 'R$' no texto, como aparecem: ['1.234,50', ...]."""
    valores = []
    posicao = texto.find("R$")
    while posicao != -1:
        inicio = posicao + 2
        while inicio < len(texto) and texto[inicio] == " ":
            inicio += 1
        fim = inicio
        while fim < len(texto) and texto[fim] in CARACTERES_DE_VALOR:
            fim += 1
        valores.append(texto[inicio:fim].rstrip(".,"))
        posicao = texto.find("R$", fim)
    return valores


def ler_reais(valor: str) -> Decimal | None:
    """'1.234,50' -> Decimal('1234.50'); devolve None se não for um valor em reais válido."""
    inteiro, virgula, centavos = valor.partition(",")
    grupos = inteiro.split(".")
    grupos_ok = grupos[0].isdecimal() and all(len(g) == 3 and g.isdecimal() for g in grupos[1:])
    centavos_ok = virgula == "" or (len(centavos) == 2 and centavos.isdecimal())
    if not (grupos_ok and centavos_ok):
        return None
    try:
        return Decimal("".join(grupos) + "." + (centavos or "00"))
    except InvalidOperation:
        return None


def valores_do_orcamento(orcamento: Orcamento) -> set[Decimal]:
    valores = {orcamento.subtotal, orcamento.desconto, orcamento.valor_final}
    for item in orcamento.itens:
        valores.update({item.preco, item.total})
    return valores


def problemas_do_resumo(texto: str, orcamento: Orcamento) -> list[str]:
    """A lista do que está errado no resumo; vazia quando ele pode ser mostrado."""
    problemas = []
    if not texto.strip():
        problemas.append("resumo vazio")
    if len(texto) > TAMANHO_MAXIMO_RESUMO:
        problemas.append(f"resumo com mais de {TAMANHO_MAXIMO_RESUMO} caracteres")
    minusculo = texto.lower()
    if "http" in minusculo or "www." in minusculo:
        problemas.append("resumo com link")
    permitidos = valores_do_orcamento(orcamento)
    for valor in valores_citados(texto):
        if ler_reais(valor) not in permitidos:
            problemas.append(f"valor que não está no orçamento: R$ {valor}")
    return problemas
