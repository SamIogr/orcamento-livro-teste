"""O mesmo contrato da porta RepositorioClientes, nos dois adaptadores."""

from datetime import datetime

import pytest
from cryptography.fernet import Fernet

from orcamento.adaptadores.cifra import Cifra
from orcamento.adaptadores.memoria import RepositorioClientesEmMemoria
from orcamento.adaptadores.sqlite import RepositorioClientesSQLite, conectar
from orcamento.dominio.clientes import DadosDoCliente

MOMENTO = datetime(2026, 12, 7, 10, 30, 0)
MARIA = DadosDoCliente("Maria Exemplo", "maria@example.com")


@pytest.fixture(params=["memoria", "sqlite"])
def repositorio(request, tmp_path):
    if request.param == "memoria":
        yield RepositorioClientesEmMemoria()
    else:
        conexao = conectar(tmp_path / "orcamentos.db")
        yield RepositorioClientesSQLite(conexao, Cifra(Fernet(Fernet.generate_key())))
        conexao.close()


def test_incluir_e_buscar(repositorio):
    numero = repositorio.incluir(MARIA, MOMENTO)
    cliente = repositorio.buscar(numero)
    assert cliente is not None
    assert (cliente.nome, cliente.contato, cliente.cadastrado_em) == (
        "Maria Exemplo",
        "maria@example.com",
        MOMENTO,
    )


def test_atualizar_e_eliminar(repositorio):
    numero = repositorio.incluir(MARIA, MOMENTO)
    assert repositorio.atualizar(numero, DadosDoCliente("Maria", "11987654321"), MOMENTO)
    assert repositorio.buscar(numero).contato == "11987654321"
    assert repositorio.eliminar(numero) is True
    assert repositorio.buscar(numero) is None
    assert repositorio.atualizar(numero, MARIA, MOMENTO) is False
    assert repositorio.eliminar(numero) is False


def test_numero_de_cliente_eliminado_nao_volta(repositorio):
    primeiro = repositorio.incluir(MARIA, MOMENTO)
    repositorio.eliminar(primeiro)
    assert repositorio.incluir(MARIA, MOMENTO) != primeiro
