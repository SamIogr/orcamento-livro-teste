"""Testes dos casos de uso com o repositório em memória: nenhum arquivo é criado."""

from datetime import datetime
from decimal import Decimal

import pytest

from orcamento.adaptadores.memoria import RepositorioEmMemoria
from orcamento.aplicacao.servicos import ServicoDeOrcamentos
from orcamento.dominio.modelos import Item, Orcamento

MOMENTO = datetime(2026, 12, 7, 10, 30, 15, 123456)


@pytest.fixture
def servico():
    return ServicoDeOrcamentos(RepositorioEmMemoria(), relogio=lambda: MOMENTO)


def orcamento_com(*itens: Item) -> Orcamento:
    orcamento = Orcamento()
    for item in itens:
        orcamento.adicionar(item)
    return orcamento


def test_registrar_numera_e_guarda_a_data_sem_microssegundos(servico):
    registro = servico.registrar(orcamento_com(Item("Cabo HDMI", Decimal("68.55"), 3)))
    assert registro.numero == 1
    assert registro.data == datetime(2026, 12, 7, 10, 30, 15)
    assert registro.valor_final == Decimal("185.08")
    assert servico.buscar(1) == registro


def test_orcamento_vazio_nao_e_registrado(servico):
    with pytest.raises(ValueError):
        servico.registrar(Orcamento())
    assert servico.listar() == []


def test_buscar_numero_que_nao_existe_devolve_none(servico):
    assert servico.buscar(99) is None


def test_mais_vendidos_soma_e_ordena(servico):
    servico.registrar(orcamento_com(Item("Mouse", Decimal("45.90"), 3)))
    servico.registrar(orcamento_com(Item("Teclado", Decimal("150.00"), 2)))
    servico.registrar(orcamento_com(Item("Mouse", Decimal("45.90"), 2)))
    ranking = servico.mais_vendidos()
    assert [(p.nome, p.unidades, p.total) for p in ranking] == [
        ("Mouse", 5, Decimal("229.50")),
        ("Teclado", 2, Decimal("300.00")),
    ]
