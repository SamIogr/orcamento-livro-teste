"""Demonstração de testes baseados em propriedades (invariantes), camada 🔴.

Em projetos maiores, a biblioteca `hypothesis` gera entradas automaticamente
e encolhe falhas (shrinking). Aqui usamos um gerador determinístico (seed fixa)
para ilustrar a ideia sem exigir bibliotecas extras.
"""

import random
from decimal import Decimal

from orcamento.calculos import LIMITE_DESCONTO, calcular_desconto


def test_propriedades_do_desconto_em_centenas_de_valores():
    gerador = random.Random(42)

    for _ in range(500):
        centavos = gerador.randint(0, 500_000)
        subtotal = Decimal(centavos) / Decimal("100")
        desconto = calcular_desconto(subtotal)

        # Propriedade 1: o desconto nunca é negativo nem maior que o subtotal
        assert Decimal("0.00") <= desconto <= subtotal

        # Propriedade 2: até o limite (inclusive), o desconto é sempre zero
        if subtotal <= LIMITE_DESCONTO:
            assert desconto == Decimal("0.00")
        else:
            # Propriedade 3: acima do limite, há desconto positivo
            assert desconto > Decimal("0.00")

        # Propriedade 4: o desconto sempre tem exatamente duas casas decimais
        assert desconto == desconto.quantize(Decimal("0.01"))
