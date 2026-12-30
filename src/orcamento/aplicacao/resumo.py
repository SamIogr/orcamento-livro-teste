"""O caso de uso do resumo em linguagem natural (Capítulo 27).

O serviço não sabe qual modelo escreve o resumo: ele conversa com uma
porta, o Redator. E nunca mostra o que o redator devolveu sem conferir.
"""

from dataclasses import dataclass
from typing import Protocol

from orcamento.dominio.modelos import Orcamento
from orcamento.dominio.resumo import problemas_do_resumo


class Redator(Protocol):
    """Porta de saída: quem escreve o resumo. Devolve None se não conseguiu."""

    def escrever(self, orcamento: Orcamento) -> str | None: ...


@dataclass(frozen=True)
class Resumo:
    texto: str | None  # None: não há resumo para mostrar
    problemas: tuple[str, ...] = ()


class ServicoDeResumo:
    def __init__(self, redator: Redator) -> None:
        self._redator = redator

    def resumir(self, orcamento: Orcamento) -> Resumo:
        texto = self._redator.escrever(orcamento)
        if texto is None:
            return Resumo(None, ("o redator não devolveu um resumo",))
        problemas = problemas_do_resumo(texto, orcamento)
        if problemas:
            return Resumo(None, tuple(problemas))
        return Resumo(texto.strip())
