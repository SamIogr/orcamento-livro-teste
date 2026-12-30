"""Propriedades (invariantes) do desconto em 500 subtotais sorteados (Capítulo 13)."""

import random
from decimal import Decimal

from orcamento.dominio.modelos import LIMITE_DESCONTO, DescontoPadrao


def test_propriedades_do_desconto_em_centenas_de_valores():
    gerador = random.Random(42)
    politica = DescontoPadrao()
    for _ in range(500):
        subtotal = Decimal(gerador.randint(0, 500_000)) / Decimal("100")
        desconto = politica.calcular(subtotal)
        assert Decimal("0.00") <= desconto <= subtotal
        if subtotal <= LIMITE_DESCONTO:
            assert desconto == Decimal("0.00")
        else:
            assert desconto > Decimal("0.00")
        assert desconto == desconto.quantize(Decimal("0.01"))
