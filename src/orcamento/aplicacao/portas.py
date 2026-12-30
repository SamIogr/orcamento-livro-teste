"""As portas da aplicação: o que o núcleo precisa do mundo de fora (Capítulos 18 e 19).

Uma porta é só um contrato (um Protocol, Capítulo 14). Quem guarda os
orçamentos de verdade é um adaptador: o SQLite, no programa, ou uma lista
na memória, nos testes. O serviço não sabe qual dos dois está usando.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from orcamento.dominio.clientes import DadosDoCliente
from orcamento.dominio.modelos import Item, Orcamento


@dataclass(frozen=True)
class OrcamentoRegistrado:
    """Um orçamento já guardado: número, data e os valores da época em que foi salvo."""

    numero: int
    data: datetime
    itens: tuple[Item, ...]
    subtotal: Decimal
    desconto: Decimal
    valor_final: Decimal
    cliente: int | None = None  # o número do cliente, se o orçamento foi feito para alguém

    @property
    def unidades(self) -> int:
        return sum(item.quantidade for item in self.itens)


@dataclass(frozen=True)
class ProdutoVendido:
    """Uma linha do ranking de produtos mais vendidos."""

    nome: str
    unidades: int
    total: Decimal


class RepositorioOrcamentos(Protocol):
    """Porta de saída: onde os orçamentos ficam guardados."""

    def salvar(
        self, orcamento: Orcamento, momento: datetime, cliente: int | None = None
    ) -> int: ...

    def buscar(self, numero: int) -> OrcamentoRegistrado | None: ...

    def listar(self) -> list[OrcamentoRegistrado]: ...

    def mais_vendidos(self, limite: int) -> list[ProdutoVendido]: ...

    def do_cliente(self, cliente: int) -> list[OrcamentoRegistrado]: ...

    def desvincular_cliente(self, cliente: int) -> int: ...

    def ultimo_do_cliente(self, cliente: int) -> datetime | None: ...


# --- Capítulo 19: clientes e atendentes ---


@dataclass(frozen=True)
class ClienteRegistrado:
    """Um cliente já guardado, com as datas que o prazo de guarda usa."""

    numero: int
    nome: str
    contato: str
    cadastrado_em: datetime
    atualizado_em: datetime


class RepositorioClientes(Protocol):
    """Porta de saída: onde os clientes ficam guardados."""

    def incluir(self, dados: DadosDoCliente, momento: datetime) -> int: ...

    def buscar(self, numero: int) -> ClienteRegistrado | None: ...

    def listar(self) -> list[ClienteRegistrado]: ...

    def atualizar(self, numero: int, dados: DadosDoCliente, momento: datetime) -> bool: ...

    def eliminar(self, numero: int) -> bool: ...


class RepositorioAtendentes(Protocol):
    """Porta de saída: as contas de quem trabalha na loja (usuário e hash da senha)."""

    def incluir(self, usuario: str, hash_da_senha: str) -> None: ...

    def hash_da_senha(self, usuario: str) -> str | None: ...

    def trocar_hash(self, usuario: str, hash_da_senha: str) -> None: ...


class GuardaSenhas(Protocol):
    """Porta de saída: transforma senhas em hash e confere senhas digitadas."""

    def gerar_hash(self, senha: str) -> str: ...

    def conferir(self, hash_da_senha: str | None, senha: str) -> bool:
        """Confere a senha. Com hash None (conta inexistente), gasta o mesmo tempo e dá False."""
        ...

    def precisa_refazer(self, hash_da_senha: str) -> bool: ...
