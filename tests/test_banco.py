"""Testes do banco de dados SQLite (Capítulo 16), sempre num arquivo temporário."""

import sqlite3
from datetime import datetime
from decimal import Decimal

import pytest

from orcamento.armazenamento import montar_registro
from orcamento.armazenamento import salvar_orcamento as salvar_em_json
from orcamento.banco import (
    conectar,
    contar_orcamentos,
    de_centavos,
    listar_orcamentos,
    migrar_do_json,
    para_centavos,
    produtos_mais_vendidos,
    salvar_orcamento,
    versao_do_esquema,
)


def registro_exemplo(nome="Teclado", preco="120.00", quantidade=2, dia=4):
    itens = [{"nome": nome, "preco": Decimal(preco), "quantidade": quantidade}]
    subtotal = Decimal(preco) * quantidade
    desconto = (
        (subtotal * Decimal("0.10")).quantize(Decimal("0.01"))
        if subtotal > 200
        else Decimal("0.00")
    )
    return montar_registro(itens, subtotal, desconto, datetime(2026, 12, dia, 10, 30, 0))


@pytest.fixture
def conexao(tmp_path):
    conexao = conectar(tmp_path / "orcamentos.db")
    yield conexao
    conexao.close()


def test_centavos_ida_e_volta_sem_perder_nada():
    assert para_centavos(Decimal("68.55")) == 6855
    assert de_centavos(6855) == Decimal("68.55")
    assert str(de_centavos(150)) == "1.50"


def test_centavos_recusa_mais_de_duas_casas():
    with pytest.raises(ValueError):
        para_centavos(Decimal("1.005"))


def test_esquema_criado_na_versao_1_e_nao_recriado(tmp_path):
    caminho = tmp_path / "orcamentos.db"
    primeira = conectar(caminho)
    salvar_orcamento(primeira, registro_exemplo())
    assert versao_do_esquema(primeira) == 1
    primeira.close()

    segunda = conectar(caminho)
    assert contar_orcamentos(segunda) == 1
    segunda.close()


def test_salvar_e_listar_mantem_valores_exatos(conexao):
    numero = salvar_orcamento(conexao, registro_exemplo())
    historico = listar_orcamentos(conexao)

    assert numero == 1
    assert len(historico) == 1
    assert historico[0].valor_final == Decimal("216.00")
    assert historico[0].itens[0].preco == Decimal("120.00")


def test_listar_junta_varios_itens_no_mesmo_orcamento(conexao):
    itens = [
        {"nome": "Teclado", "preco": Decimal("150.00"), "quantidade": 2},
        {"nome": "Mouse", "preco": Decimal("45.90"), "quantidade": 1},
    ]
    registro = montar_registro(itens, Decimal("345.90"), Decimal("34.59"), datetime(2026, 12, 5))
    salvar_orcamento(conexao, registro)

    historico = listar_orcamentos(conexao)
    assert len(historico) == 1
    assert [item.nome for item in historico[0].itens] == ["Teclado", "Mouse"]


def test_transacao_nao_grava_nada_se_um_item_for_invalido(conexao):
    registro = registro_exemplo()
    registro["itens"].append({"nome": "Cabo", "preco": "10.00", "quantidade": 0})

    with pytest.raises(sqlite3.IntegrityError):
        salvar_orcamento(conexao, registro)

    assert contar_orcamentos(conexao) == 0
    assert conexao.execute("SELECT COUNT(*) FROM itens").fetchone()[0] == 0


def test_chave_estrangeira_recusa_item_sem_orcamento(conexao):
    with pytest.raises(sqlite3.IntegrityError):
        conexao.execute(
            "INSERT INTO itens (orcamento_id, nome, preco_centavos, quantidade)"
            " VALUES (999, 'Fantasma', 100, 1)"
        )


def test_nome_malicioso_e_guardado_como_texto_comum(conexao):
    nome = "Robert'); DROP TABLE itens;--"
    salvar_orcamento(conexao, registro_exemplo(nome=nome))

    assert listar_orcamentos(conexao)[0].itens[0].nome == nome
    tabelas = {linha[0] for linha in conexao.execute("SELECT name FROM sqlite_master")}
    assert "itens" in tabelas


def test_produtos_mais_vendidos_soma_e_ordena(conexao):
    salvar_orcamento(conexao, registro_exemplo("Mouse", "45.90", 3, dia=1))
    salvar_orcamento(conexao, registro_exemplo("Teclado", "150.00", 2, dia=2))
    salvar_orcamento(conexao, registro_exemplo("Mouse", "45.90", 2, dia=3))

    ranking = produtos_mais_vendidos(conexao)
    assert ranking[0] == ("Mouse", 5, Decimal("229.50"))
    assert ranking[1] == ("Teclado", 2, Decimal("300.00"))


def test_migrar_do_json_leva_o_historico_uma_unica_vez(tmp_path, conexao):
    caminho_json = tmp_path / "historico.json"
    salvar_em_json(registro_exemplo(dia=1), caminho_json)
    salvar_em_json(registro_exemplo("Mouse", "45.90", 1, dia=2), caminho_json)

    assert migrar_do_json(conexao, caminho_json) == 2
    assert contar_orcamentos(conexao) == 2
    assert not caminho_json.exists()
    assert len(list(tmp_path.glob("historico.migrado-*.json"))) == 1
    assert migrar_do_json(conexao, caminho_json) == 0
