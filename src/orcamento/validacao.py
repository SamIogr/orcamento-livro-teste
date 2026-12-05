"""Formato esperado do histórico em JSON, validado com Pydantic (Capítulo 15).

O arquivo historico.json vem de fora do programa: alguém pode tê-lo editado
à mão, ou ele pode ter sido gravado por uma versão antiga. Por isso, tudo o
que é lido dele passa por estes modelos antes de ser usado.
"""

from decimal import Decimal

from pydantic import BaseModel, Field, TypeAdapter

from orcamento.calculos import QUANTIDADE_MAXIMA


class ItemSalvo(BaseModel):
    """Um item como fica gravado no histórico (preço em texto com duas casas)."""

    nome: str = Field(min_length=1, max_length=80)
    preco: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    quantidade: int = Field(ge=1, le=QUANTIDADE_MAXIMA)


class RegistroSalvo(BaseModel):
    """Um orçamento como fica gravado no histórico."""

    data: str
    itens: list[ItemSalvo] = Field(min_length=1)
    subtotal: Decimal = Field(ge=0, decimal_places=2)
    desconto: Decimal = Field(ge=0, decimal_places=2)
    valor_final: Decimal = Field(ge=0, decimal_places=2)


VALIDADOR_HISTORICO = TypeAdapter(list[RegistroSalvo])
