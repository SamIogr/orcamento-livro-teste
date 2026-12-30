"""Testes do adaptador de arquivos: histórico antigo em JSON e relatório em CSV."""

from datetime import datetime
from decimal import Decimal

import pytest

from orcamento.adaptadores.arquivos import carregar_historico_json, exportar_csv
from orcamento.aplicacao.portas import OrcamentoRegistrado
from orcamento.dominio.modelos import Item


def test_historico_ausente_devolve_lista_vazia(tmp_path):
    assert carregar_historico_json(tmp_path / "historico.json") == []


def test_historico_corrompido_e_preservado_e_lanca_erro(tmp_path):
    caminho = tmp_path / "historico.json"
    caminho.write_text("{json quebrado", encoding="utf-8")
    with pytest.raises(ValueError, match="corrompido"):
        carregar_historico_json(caminho)
    assert len(list(tmp_path.glob("historico.corrompido-*.json"))) == 1


def test_historico_com_dado_invalido_e_preservado_e_lanca_erro(tmp_path):
    caminho = tmp_path / "historico.json"
    caminho.write_text(
        '[{"data": "2026-12-04T10:30:00",'
        ' "itens": [{"nome": "Mouse", "preco": "abc", "quantidade": 2}],'
        ' "subtotal": "151.00", "desconto": "0.00", "valor_final": "151.00"}]',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="1 dado"):
        carregar_historico_json(caminho)
    assert not caminho.exists()


def test_exportar_csv_usa_virgula_decimal_e_ponto_e_virgula(tmp_path):
    registro = OrcamentoRegistrado(
        numero=7,
        data=datetime(2026, 12, 4, 10, 30, 0),
        itens=(Item("Mouse", Decimal("75.50"), 2),),
        subtotal=Decimal("151.00"),
        desconto=Decimal("0.00"),
        valor_final=Decimal("151.00"),
    )
    caminho = tmp_path / "orcamentos.csv"
    exportar_csv([registro], caminho)
    conteudo = caminho.read_text(encoding="utf-8-sig")
    assert "numero;data;produto;quantidade;preco_unitario;total_item" in conteudo
    assert "7;2026-12-04T10:30:00;Mouse;2;75,50;151,00" in conteudo
