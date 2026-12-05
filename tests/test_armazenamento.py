"""Testes de integração do armazenamento em JSON e CSV (usando tmp_path)."""

from datetime import datetime
from decimal import Decimal

import pytest

from orcamento.armazenamento import (
    carregar_historico,
    exportar_csv,
    montar_registro,
    salvar_orcamento,
)
from orcamento.validacao import VALIDADOR_HISTORICO


def test_carregar_historico_ausente_devolve_lista_vazia(tmp_path):
    caminho = tmp_path / "historico.json"
    assert carregar_historico(caminho) == []


def test_salvar_e_carregar_orcamento_em_json(tmp_path):
    caminho = tmp_path / "historico.json"
    itens = [{"nome": "Teclado", "preco": Decimal("120.00"), "quantidade": 2}]
    registro = montar_registro(
        itens,
        subtotal=Decimal("240.00"),
        desconto=Decimal("24.00"),
        momento=datetime(2026, 12, 4, 10, 30, 0),
    )

    salvar_orcamento(registro, caminho)
    historico = carregar_historico(caminho)

    assert len(historico) == 1
    assert historico[0].valor_final == Decimal("216.00")
    assert historico[0].itens[0].nome == "Teclado"
    assert '"valor_final": "216.00"' in caminho.read_text(encoding="utf-8")


def test_historico_corrompido_e_preservado_e_lanca_erro(tmp_path):
    caminho = tmp_path / "historico.json"
    caminho.write_text("{json quebrado", encoding="utf-8")

    with pytest.raises(ValueError, match="corrompido"):
        carregar_historico(caminho)

    copias = list(tmp_path.glob("historico.corrompido-*.json"))
    assert len(copias) == 1


def test_historico_com_dado_invalido_e_preservado_e_lanca_erro(tmp_path):
    caminho = tmp_path / "historico.json"
    caminho.write_text(
        '[{"data": "2026-12-04T10:30:00",'
        ' "itens": [{"nome": "Mouse", "preco": "abc", "quantidade": 2}],'
        ' "subtotal": "151.00", "desconto": "0.00", "valor_final": "151.00"}]',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="1 dado"):
        carregar_historico(caminho)

    copias = list(tmp_path.glob("historico.invalido-*.json"))
    assert len(copias) == 1
    assert not caminho.exists()


def test_exportar_csv_usa_virgula_decimal_e_ponto_e_virgula(tmp_path):
    caminho_csv = tmp_path / "orcamentos.csv"
    historico = VALIDADOR_HISTORICO.validate_python(
        [
            {
                "data": "2026-12-04T10:30:00",
                "itens": [{"nome": "Mouse", "preco": "75.50", "quantidade": 2}],
                "subtotal": "151.00",
                "desconto": "0.00",
                "valor_final": "151.00",
            }
        ]
    )

    exportar_csv(historico, caminho_csv)
    conteudo = caminho_csv.read_text(encoding="utf-8-sig")

    assert "data;produto;quantidade;preco_unitario;total_item" in conteudo
    assert "2026-12-04T10:30:00;Mouse;2;75,50;151,00" in conteudo
