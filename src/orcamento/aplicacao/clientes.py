"""Os casos de uso do cadastro de clientes (Capítulo 19).

Cada pedido do titular que o sistema pode atender sozinho vira um método:
confirmar e acessar (buscar e copia, art. 18, I e II, da LGPD), corrigir
(art. 18, III) e eliminar (arts. 15 e 16). O prazo de guarda vira
eliminar_inativos.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from orcamento.aplicacao.portas import (
    ClienteRegistrado,
    OrcamentoRegistrado,
    RepositorioClientes,
    RepositorioOrcamentos,
)
from orcamento.dominio.clientes import DadosDoCliente

# Decisão da loja, registrada aqui e na política de privacidade: o cadastro é
# eliminado dois anos depois do último orçamento ou da última atualização.
PRAZO_DE_GUARDA = timedelta(days=730)


@dataclass(frozen=True)
class CopiaDosDados:
    """Tudo o que o sistema guarda sobre um cliente (art. 18, II, e art. 19)."""

    cliente: ClienteRegistrado
    orcamentos: list[OrcamentoRegistrado]
    gerada_em: datetime


class ServicoDeClientes:
    def __init__(
        self,
        clientes: RepositorioClientes,
        orcamentos: RepositorioOrcamentos,
        relogio: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._clientes = clientes
        self._orcamentos = orcamentos
        self._relogio = relogio

    def _agora(self) -> datetime:
        return self._relogio().replace(microsecond=0)

    def cadastrar(self, nome: str, contato: str) -> ClienteRegistrado:
        """Confere os dados (ValueError se inválidos) e guarda o cliente."""
        dados = DadosDoCliente.criar(nome, contato)
        momento = self._agora()
        numero = self._clientes.incluir(dados, momento)
        return ClienteRegistrado(numero, dados.nome, dados.contato, momento, momento)

    def buscar(self, numero: int) -> ClienteRegistrado | None:
        return self._clientes.buscar(numero)

    def listar(self) -> list[ClienteRegistrado]:
        return self._clientes.listar()

    def corrigir(self, numero: int, nome: str, contato: str) -> ClienteRegistrado | None:
        """Direito de correção (art. 18, III). None se o cliente não existe."""
        dados = DadosDoCliente.criar(nome, contato)
        if not self._clientes.atualizar(numero, dados, self._agora()):
            return None
        return self._clientes.buscar(numero)

    def copia(self, numero: int) -> CopiaDosDados | None:
        """Direito de acesso (art. 18, II): o cadastro e os orçamentos ligados a ele."""
        cliente = self._clientes.buscar(numero)
        if cliente is None:
            return None
        return CopiaDosDados(cliente, self._orcamentos.do_cliente(numero), self._agora())

    def eliminar(self, numero: int) -> bool:
        """Pedido de eliminação: fim do tratamento (art. 15, III) e eliminação (art. 16).

        O cadastro some. Os orçamentos ficam, mas sem a ligação com a pessoa:
        sobram só produtos, preços e datas, que não identificam ninguém
        (dado anonimizado, que o art. 16, IV, permite conservar).
        """
        if self._clientes.buscar(numero) is None:
            return False
        self._orcamentos.desvincular_cliente(numero)
        return self._clientes.eliminar(numero)

    def eliminar_inativos(self) -> list[int]:
        """Aplica o prazo de guarda. Devolve os números dos cadastros eliminados."""
        limite = self._agora() - PRAZO_DE_GUARDA
        eliminados = []
        for cliente in self._clientes.listar():
            ultimo = self._orcamentos.ultimo_do_cliente(cliente.numero)
            movimento = max(cliente.atualizado_em, ultimo) if ultimo else cliente.atualizado_em
            if movimento < limite and self.eliminar(cliente.numero):
                eliminados.append(cliente.numero)
        return eliminados
