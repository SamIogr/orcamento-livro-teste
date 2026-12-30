"""O preço de costume de cada produto, aprendido com o histórico (Capítulo 26).

Nenhuma tabela de preços foi escrita à mão. A referência olha os orçamentos
já salvos, guarda a mediana do preço de cada produto e desconfia de um preço
mais de 3 vezes acima ou abaixo dela, como a vírgula esquecida (75,50 → 7550).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from orcamento.dominio.modelos import Item

MINIMO_DE_EXEMPLOS = 5  # com menos do que isso, não há "costume" para comparar
FATOR = Decimal(3)


def mediana(valores: list[Decimal]) -> Decimal:
    """O valor do meio, com os valores em ordem; com dois no meio, a média deles."""
    if not valores:
        raise ValueError("A mediana precisa de pelo menos um valor.")
    ordem = sorted(valores)
    meio = len(ordem) // 2
    if len(ordem) % 2 == 1:
        return ordem[meio]
    return (ordem[meio - 1] + ordem[meio]) / 2


def chave(nome: str) -> str:
    """'Mouse sem fio' e 'mouse SEM fio ' são o mesmo produto."""
    return " ".join(nome.split()).casefold()


@dataclass(frozen=True)
class PrecoSuspeito:
    produto: str
    preco: Decimal
    de_costume: Decimal


class ReferenciaDePrecos:
    def __init__(self, de_costume: dict[str, Decimal]) -> None:
        self._de_costume = de_costume

    @classmethod
    def aprender(cls, itens: Iterable[Item]) -> "ReferenciaDePrecos":
        """O "treino": junta os preços de cada produto e guarda a mediana."""
        precos: dict[str, list[Decimal]] = {}
        for item in itens:
            precos.setdefault(chave(item.nome), []).append(item.preco)
        return cls(
            {
                nome: mediana(lista)
                for nome, lista in precos.items()
                if len(lista) >= MINIMO_DE_EXEMPLOS
            }
        )

    def de_costume(self, produto: str) -> Decimal | None:
        return self._de_costume.get(chave(produto))

    def conferir(self, item: Item) -> PrecoSuspeito | None:
        """O "uso": devolve um aviso se o preço fugir do costume, ou None."""
        costume = self.de_costume(item.nome)
        if costume is None or costume == 0:
            return None
        if item.preco > costume * FATOR or item.preco * FATOR < costume:
            return PrecoSuspeito(item.nome, item.preco, costume)
        return None
