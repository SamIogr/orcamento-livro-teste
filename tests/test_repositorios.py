"""O mesmo contrato, testado nos dois adaptadores da porta RepositorioOrcamentos.

Se um terceiro adaptador aparecer (PostgreSQL, por exemplo), basta incluí-lo
na lista da fixture: os testes são os mesmos.
"""

from datetime import datetime
from decimal import Decimal

import pytest

from orcamento.adaptadores.memoria import RepositorioEmMemoria
from orcamento.adaptadores.sqlite import RepositorioSQLite, conectar
from orcamento.dominio.modelos import Item, Orcamento

MOMENTO = datetime(2026, 12, 7, 10, 30, 0)


@pytest.fixture(params=["memoria", "sqlite"])
def repositorio(request, tmp_path):
    if request.param == "memoria":
        yield RepositorioEmMemoria()
    else:
        conexao = conectar(tmp_path / "orcamentos.db")
        yield RepositorioSQLite(conexao)
        conexao.close()


def orcamento_com(*itens: Item) -> Orcamento:
    orcamento = Orcamento()
    for item in itens:
        orcamento.adicionar(item)
    return orcamento


def test_salvar_e_buscar_devolve_os_mesmos_valores(repositorio):
    orcamento = orcamento_com(
        Item("Teclado", Decimal("150.00"), 2), Item("Mouse", Decimal("45.90"), 1)
    )
    numero = repositorio.salvar(orcamento, MOMENTO)
    registro = repositorio.buscar(numero)

    assert registro is not None
    assert registro.numero == numero
    assert registro.data == MOMENTO
    assert registro.itens == orcamento.itens
    assert (registro.subtotal, registro.desconto, registro.valor_final) == (
        Decimal("345.90"),
        Decimal("34.59"),
        Decimal("311.31"),
    )


def test_numeros_crescem_e_listar_traz_todos_em_ordem(repositorio):
    primeiro = repositorio.salvar(orcamento_com(Item("A", Decimal("1.00"), 1)), MOMENTO)
    segundo = repositorio.salvar(orcamento_com(Item("B", Decimal("2.00"), 1)), MOMENTO)
    assert segundo > primeiro
    assert [r.numero for r in repositorio.listar()] == [primeiro, segundo]


def test_buscar_numero_que_nao_existe(repositorio):
    assert repositorio.buscar(42) is None


def test_mais_vendidos_respeita_o_limite(repositorio):
    for nome, quantidade in [("A", 1), ("B", 3), ("C", 2)]:
        repositorio.salvar(orcamento_com(Item(nome, Decimal("1.00"), quantidade)), MOMENTO)
    assert [p.nome for p in repositorio.mais_vendidos(2)] == ["B", "C"]


def test_orcamentos_de_um_cliente_e_desvincular(repositorio):
    """Capítulo 19. No SQLite, o cliente precisa existir (chave estrangeira)."""
    if isinstance(repositorio, RepositorioSQLite):
        repositorio._conexao.execute(
            "INSERT INTO clientes (nome, contato_cifrado, cadastrado_em, atualizado_em)"
            " VALUES ('Maria', x'00', '2026-12-07', '2026-12-07')"
        )
    depois = MOMENTO.replace(day=8)
    primeiro = repositorio.salvar(orcamento_com(Item("A", Decimal("1.00"), 1)), MOMENTO, 1)
    repositorio.salvar(orcamento_com(Item("B", Decimal("2.00"), 1)), depois)
    terceiro = repositorio.salvar(orcamento_com(Item("C", Decimal("3.00"), 1)), depois, 1)
    assert [r.numero for r in repositorio.do_cliente(1)] == [primeiro, terceiro]
    assert repositorio.ultimo_do_cliente(1) == depois
    assert repositorio.desvincular_cliente(1) == 2
    assert repositorio.do_cliente(1) == []
    assert repositorio.ultimo_do_cliente(1) is None
    assert len(repositorio.listar()) == 3
