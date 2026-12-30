"""Adaptadores em memória: cumprem as mesmas portas do SQLite, guardando tudo em listas.

Serve para testar o serviço e a API sem criar arquivo nenhum. Os dados
somem quando o programa termina.
"""

from collections import defaultdict
from dataclasses import replace
from datetime import datetime
from decimal import Decimal

from orcamento.aplicacao.portas import ClienteRegistrado, OrcamentoRegistrado, ProdutoVendido
from orcamento.dominio.clientes import DadosDoCliente
from orcamento.dominio.modelos import Orcamento


class RepositorioEmMemoria:
    def __init__(self) -> None:
        self._registros: list[OrcamentoRegistrado] = []

    def salvar(self, orcamento: Orcamento, momento: datetime, cliente: int | None = None) -> int:
        numero = len(self._registros) + 1
        self._registros.append(
            OrcamentoRegistrado(
                numero=numero,
                data=momento,
                itens=orcamento.itens,
                subtotal=orcamento.subtotal,
                desconto=orcamento.desconto,
                valor_final=orcamento.valor_final,
                cliente=cliente,
            )
        )
        return numero

    def buscar(self, numero: int) -> OrcamentoRegistrado | None:
        for registro in self._registros:
            if registro.numero == numero:
                return registro
        return None

    def listar(self) -> list[OrcamentoRegistrado]:
        return list(self._registros)

    def mais_vendidos(self, limite: int) -> list[ProdutoVendido]:
        unidades: defaultdict[str, int] = defaultdict(int)
        totais: defaultdict[str, Decimal] = defaultdict(Decimal)
        for registro in self._registros:
            for item in registro.itens:
                unidades[item.nome] += item.quantidade
                totais[item.nome] += item.total
        ordem = sorted(unidades, key=lambda nome: (-unidades[nome], nome))
        return [ProdutoVendido(nome, unidades[nome], totais[nome]) for nome in ordem[:limite]]

    def do_cliente(self, cliente: int) -> list[OrcamentoRegistrado]:
        return [r for r in self._registros if r.cliente == cliente]

    def desvincular_cliente(self, cliente: int) -> int:
        ligados = [i for i, r in enumerate(self._registros) if r.cliente == cliente]
        for i in ligados:
            self._registros[i] = replace(self._registros[i], cliente=None)
        return len(ligados)

    def ultimo_do_cliente(self, cliente: int) -> datetime | None:
        datas = [r.data for r in self.do_cliente(cliente)]
        return max(datas) if datas else None


class RepositorioClientesEmMemoria:
    def __init__(self) -> None:
        self._clientes: dict[int, ClienteRegistrado] = {}
        self._ultimo_numero = 0

    def incluir(self, dados: DadosDoCliente, momento: datetime) -> int:
        self._ultimo_numero += 1
        numero = self._ultimo_numero
        self._clientes[numero] = ClienteRegistrado(
            numero, dados.nome, dados.contato, momento, momento
        )
        return numero

    def buscar(self, numero: int) -> ClienteRegistrado | None:
        return self._clientes.get(numero)

    def listar(self) -> list[ClienteRegistrado]:
        return [self._clientes[n] for n in sorted(self._clientes)]

    def atualizar(self, numero: int, dados: DadosDoCliente, momento: datetime) -> bool:
        if numero not in self._clientes:
            return False
        self._clientes[numero] = replace(
            self._clientes[numero], nome=dados.nome, contato=dados.contato, atualizado_em=momento
        )
        return True

    def eliminar(self, numero: int) -> bool:
        return self._clientes.pop(numero, None) is not None


class RepositorioAtendentesEmMemoria:
    def __init__(self) -> None:
        self._hashes: dict[str, str] = {}

    def incluir(self, usuario: str, hash_da_senha: str) -> None:
        self._hashes[usuario] = hash_da_senha

    def hash_da_senha(self, usuario: str) -> str | None:
        return self._hashes.get(usuario)

    def trocar_hash(self, usuario: str, hash_da_senha: str) -> None:
        self._hashes[usuario] = hash_da_senha
