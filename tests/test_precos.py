"""O preço de costume, aprendido com o histórico (Capítulo 26)."""

from datetime import datetime
from decimal import Decimal

import pytest

from orcamento.adaptadores import terminal
from orcamento.adaptadores.memoria import RepositorioEmMemoria
from orcamento.aplicacao.servicos import ServicoDeOrcamentos
from orcamento.dominio.modelos import Item, Orcamento
from orcamento.dominio.precos import MINIMO_DE_EXEMPLOS, PrecoSuspeito, ReferenciaDePrecos, mediana

PRECOS_DO_MOUSE = ["79.90", "75.50", "82.00", "79.90", "71.91"]


def itens(nome: str, precos: list[str]) -> list[Item]:
    return [Item(nome, Decimal(p), 1) for p in precos]


def test_mediana_impar_par_e_vazia() -> None:
    assert mediana([Decimal(3), Decimal(1), Decimal(2)]) == Decimal(2)
    assert mediana([Decimal(1), Decimal(4)]) == Decimal("2.5")
    with pytest.raises(ValueError):
        mediana([])


def test_a_virgula_esquecida_e_apontada() -> None:
    referencia = ReferenciaDePrecos.aprender(itens("Mouse sem fio", PRECOS_DO_MOUSE))
    aviso = referencia.conferir(Item("mouse SEM fio", Decimal("7550.00"), 1))
    assert aviso == PrecoSuspeito("mouse SEM fio", Decimal("7550.00"), Decimal("79.90"))


@pytest.mark.parametrize(
    ("preco", "suspeito"), [("239.70", False), ("239.71", True), ("26.64", False), ("26.63", True)]
)
def test_o_limite_de_tres_vezes(preco: str, suspeito: bool) -> None:
    referencia = ReferenciaDePrecos.aprender(itens("Mouse sem fio", PRECOS_DO_MOUSE))
    assert (referencia.conferir(Item("Mouse sem fio", Decimal(preco), 1)) is not None) is suspeito


def test_sem_exemplos_suficientes_nao_ha_costume() -> None:
    poucos = PRECOS_DO_MOUSE[: MINIMO_DE_EXEMPLOS - 1]
    referencia = ReferenciaDePrecos.aprender(itens("Mouse sem fio", poucos))
    assert referencia.de_costume("Mouse sem fio") is None
    assert referencia.conferir(Item("Mouse sem fio", Decimal("7550.00"), 1)) is None


def test_o_servico_aprende_com_o_historico() -> None:
    servico = ServicoDeOrcamentos(
        RepositorioEmMemoria(), relogio=lambda: datetime(2026, 12, 29, 10, 0)
    )
    for item in itens("Mouse sem fio", PRECOS_DO_MOUSE):
        orcamento = Orcamento()
        orcamento.adicionar(item)
        servico.registrar(orcamento)
    novo = Orcamento()
    novo.adicionar(Item("Mouse sem fio", Decimal("7990.00"), 1))
    novo.adicionar(Item("Teclado", Decimal("120.00"), 1))  # sem histórico: não é julgado
    assert [aviso.produto for aviso in servico.conferir_precos(novo)] == ["Mouse sem fio"]


def test_o_terminal_mostra_o_aviso(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    servico = ServicoDeOrcamentos(
        RepositorioEmMemoria(), relogio=lambda: datetime(2026, 12, 29, 10, 0)
    )
    for item in itens("Mouse sem fio", PRECOS_DO_MOUSE):
        orcamento = Orcamento()
        orcamento.adicionar(item)
        servico.registrar(orcamento)
    respostas = iter(["Mouse sem fio", "7550", "1", "", "n"])
    monkeypatch.setattr("builtins.input", lambda _="": next(respostas))
    terminal.novo_orcamento(servico)
    assert (
        "Atenção: Mouse sem fio por R$ 7.550,00. O de costume é R$ 79,90. Confira a vírgula."
        in capsys.readouterr().out
    )
