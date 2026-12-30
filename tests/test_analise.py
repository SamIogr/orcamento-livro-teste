"""Testes da análise com pandas, da planilha, do gráfico e do comando orcamento-relatorio."""

import sys
from datetime import date, datetime
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from orcamento import relatorio
from orcamento.adaptadores.analise import (
    exportar_csv,
    exportar_grafico,
    exportar_planilha,
    gravar_com_seguranca,
    resumo_mensal,
    tabela_de_orcamentos,
)
from orcamento.adaptadores.sqlite import NOME_BANCO, RepositorioSQLite, conectar
from orcamento.aplicacao.correcao import IndiceMensal
from orcamento.dominio.modelos import Item, Orcamento


def salvar(repositorio, momento, *precos):
    orcamento = Orcamento()
    for preco in precos:
        orcamento.adicionar(Item("Produto", Decimal(preco), 1))
    repositorio.salvar(orcamento, momento)


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    """Uma pasta de dados com 3 orçamentos em novembro e 1 em dezembro."""
    monkeypatch.setenv("ORCAMENTO_DADOS", str(tmp_path))
    conexao = conectar(tmp_path / NOME_BANCO)
    repositorio = RepositorioSQLite(conexao)
    salvar(repositorio, datetime(2026, 11, 3, 10, 0), "100.00")
    salvar(
        repositorio, datetime(2026, 11, 20, 15, 0), "150.00", "100.00"
    )  # 250 -> 225 com desconto
    salvar(repositorio, datetime(2026, 11, 30, 9, 0), "0.01")
    salvar(repositorio, datetime(2026, 12, 1, 9, 0), "59.90")
    conexao.close()
    return tmp_path


@pytest.fixture
def resumo(pasta):
    conexao = conectar(pasta / NOME_BANCO)
    try:
        return resumo_mensal(tabela_de_orcamentos(conexao))
    finally:
        conexao.close()


def test_resumo_por_mes(resumo):
    assert resumo["mes"].tolist() == ["2026-11", "2026-12"]
    assert resumo["orcamentos"].tolist() == [3, 1]
    assert resumo["total_centavos"].tolist() == [10000 + 22500 + 1, 5990]
    assert resumo["com_desconto"].tolist() == [1, 0]


def test_media_arredondada_no_centavo(resumo):
    # 32501 centavos / 3 = 10833,67 -> 10834 (meio para cima, sem float)
    assert resumo["media_centavos"].tolist() == [10834, 5990]


def test_banco_vazio_da_resumo_vazio(tmp_path):
    conexao = conectar(tmp_path / NOME_BANCO)
    try:
        assert resumo_mensal(tabela_de_orcamentos(conexao)).empty
    finally:
        conexao.close()


def test_csv_a_brasileira(resumo, tmp_path):
    exportar_csv(resumo, tmp_path / "r.csv")
    conteudo = (tmp_path / "r.csv").read_bytes()
    assert conteudo.startswith(b"\xef\xbb\xbfmes;orcamentos;")
    assert b"2026-11;3;32501;10834;1\n" in conteudo


def test_planilha_tem_reais_formatados(resumo, tmp_path):
    exportar_planilha(resumo, tmp_path / "r.xlsx")
    aba = load_workbook(tmp_path / "r.xlsx").active
    assert [c.value for c in aba[1]] == [
        "Mês",
        "Orçamentos",
        "Total (R$)",
        "Média (R$)",
        "Com desconto",
    ]
    assert aba["C2"].value == pytest.approx(325.01)
    assert aba["C2"].number_format == '"R$" #,##0.00'
    assert aba["A1"].font.bold


def test_grafico_e_um_png(resumo, tmp_path):
    exportar_grafico(resumo, tmp_path / "r.png")
    assert (tmp_path / "r.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_falha_no_meio_nao_estraga_o_arquivo_antigo(tmp_path):
    destino = tmp_path / "r.csv"
    destino.write_text("versão boa", encoding="utf-8")

    def escreve_e_quebra(temporario):
        temporario.write_text("pela met", encoding="utf-8")
        raise OSError("disco cheio")

    with pytest.raises(OSError):
        gravar_com_seguranca(destino, escreve_e_quebra)
    assert destino.read_text(encoding="utf-8") == "versão boa"
    assert list(tmp_path.iterdir()) == [destino]  # o temporário foi apagado


def test_relatorio_mensal_pode_rodar_duas_vezes(pasta, tmp_path):
    saida = tmp_path / "relatorios"
    assert relatorio.main(["mensal", "--saida", str(saida)]) == 0
    primeiro = (saida / "resumo-mensal.csv").read_bytes()
    assert relatorio.main(["mensal", "--saida", str(saida)]) == 0
    assert (saida / "resumo-mensal.csv").read_bytes() == primeiro
    assert sorted(p.name for p in saida.iterdir()) == [
        "resumo-mensal.csv",
        "resumo-mensal.png",
        "resumo-mensal.xlsx",
    ]


class FonteFalsa:
    def __init__(self, *argumentos, **opcoes):
        pass

    def variacoes(self, inicio, fim):
        return [IndiceMensal(date(2026, 12, 1), Decimal("1.00"))]


def test_relatorio_corrigir(pasta, monkeypatch, capsys):
    monkeypatch.setattr("orcamento.adaptadores.bcb.FonteIPCA", FonteFalsa)
    monkeypatch.setattr(
        relatorio, "date", type("Hoje", (), {"today": staticmethod(lambda: date(2027, 1, 15))})
    )
    assert relatorio.main(["corrigir", "1"]) == 0
    saida = capsys.readouterr().out
    assert "Valor da época:  R$ 100,00" in saida
    assert "IPCA de 12/2026 a 12/2026: 1,00% acumulado" in saida
    assert "Valor corrigido: R$ 101,00" in saida


def test_relatorio_corrigir_numero_inexistente(pasta, capsys):
    assert relatorio.main(["corrigir", "99"]) == 1
    assert "não existe" in capsys.readouterr().out


def test_opcao_dados_vale_mais_que_a_variavel(pasta, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ORCAMENTO_DADOS", str(tmp_path / "outra"))
    assert relatorio.main(["--dados", str(pasta), "corrigir", "4"]) == 0
    assert "Orçamento nº 4, de 01/12/2026" in capsys.readouterr().out


def test_sem_os_pacotes_de_analise_explica_o_que_instalar(pasta, tmp_path, monkeypatch, capsys):
    monkeypatch.delitem(sys.modules, "orcamento.adaptadores.analise", raising=False)
    monkeypatch.setitem(sys.modules, "pandas", None)  # finge que o pandas não está instalado
    assert relatorio.main(["mensal", "--saida", str(tmp_path / "r")]) == 1
    saida = capsys.readouterr().out
    assert "Falta um pacote de análise (pandas)" in saida
    assert 'pip install "orcamento[analise]"' in saida
