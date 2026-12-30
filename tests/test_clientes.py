"""Os casos de uso do cadastro de clientes, com os repositórios em memória."""

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from orcamento.adaptadores.memoria import RepositorioClientesEmMemoria, RepositorioEmMemoria
from orcamento.aplicacao.clientes import PRAZO_DE_GUARDA, ServicoDeClientes
from orcamento.aplicacao.servicos import ServicoDeOrcamentos
from orcamento.dominio.modelos import Item, Orcamento


class RelogioDeTeste:
    """Um relógio que só anda quando o teste manda."""

    def __init__(self) -> None:
        self.agora = datetime(2026, 12, 7, 10, 30, 0)

    def __call__(self) -> datetime:
        return self.agora


@pytest.fixture
def relogio():
    return RelogioDeTeste()


@pytest.fixture
def pecas(relogio):
    repositorio = RepositorioEmMemoria()
    clientes = ServicoDeClientes(RepositorioClientesEmMemoria(), repositorio, relogio)
    orcamentos = ServicoDeOrcamentos(repositorio, relogio)
    return clientes, orcamentos


def um_orcamento() -> Orcamento:
    orcamento = Orcamento()
    orcamento.adicionar(Item("Cabo HDMI", Decimal("68.55"), 3))
    return orcamento


def test_cadastrar_normaliza_e_numera(pecas):
    clientes, _ = pecas
    cliente = clientes.cadastrar(" Maria Exemplo ", "(11) 98765-4321")
    assert (cliente.numero, cliente.nome, cliente.contato) == (1, "Maria Exemplo", "11987654321")
    assert clientes.buscar(1) == cliente


def test_cadastro_invalido_nao_guarda_nada(pecas):
    clientes, _ = pecas
    with pytest.raises(ValueError):
        clientes.cadastrar("Maria", "123")
    assert clientes.listar() == []


def test_corrigir_troca_os_dados_e_a_data(pecas, relogio):
    clientes, _ = pecas
    clientes.cadastrar("Maria", "maria@example.com")
    relogio.agora += timedelta(days=3)
    corrigido = clientes.corrigir(1, "Maria Exemplo", "(11) 98765-4321")
    assert corrigido is not None
    assert (corrigido.nome, corrigido.contato) == ("Maria Exemplo", "11987654321")
    assert corrigido.atualizado_em - corrigido.cadastrado_em == timedelta(days=3)
    assert clientes.corrigir(99, "Ninguém", "maria@example.com") is None


def test_copia_traz_o_cadastro_e_so_os_orcamentos_do_cliente(pecas):
    clientes, orcamentos = pecas
    clientes.cadastrar("Maria", "maria@example.com")
    orcamentos.registrar(um_orcamento(), cliente=1)
    orcamentos.registrar(um_orcamento())  # de balcão, sem cliente
    copia = clientes.copia(1)
    assert copia is not None
    assert copia.cliente.nome == "Maria"
    assert [o.numero for o in copia.orcamentos] == [1]
    assert clientes.copia(99) is None


def test_eliminar_apaga_o_cadastro_e_desliga_os_orcamentos(pecas):
    clientes, orcamentos = pecas
    clientes.cadastrar("Maria", "maria@example.com")
    orcamentos.registrar(um_orcamento(), cliente=1)
    assert clientes.eliminar(1) is True
    assert clientes.buscar(1) is None
    restante = orcamentos.buscar(1)
    assert restante is not None and restante.cliente is None  # o orçamento fica, sem a pessoa
    assert restante.valor_final == Decimal("185.08")
    assert clientes.eliminar(1) is False


def test_prazo_de_guarda_conta_do_ultimo_movimento(pecas, relogio):
    clientes, orcamentos = pecas
    clientes.cadastrar("Sem orçamento", "a@example.com")  # nº 1
    clientes.cadastrar("Com orçamento", "b@example.com")  # nº 2
    relogio.agora += timedelta(days=400)
    orcamentos.registrar(um_orcamento(), cliente=2)
    relogio.agora += PRAZO_DE_GUARDA - timedelta(days=400)
    assert clientes.eliminar_inativos() == []  # exatamente no limite: ainda fica
    relogio.agora += timedelta(days=1)
    assert clientes.eliminar_inativos() == [1]
    relogio.agora += timedelta(days=400)
    assert clientes.eliminar_inativos() == [2]
    assert clientes.listar() == []
