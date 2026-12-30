"""Testes do que só o adaptador SQLite tem: centavos, esquema, transações, migração."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal

import pytest

from orcamento.adaptadores.sqlite import (
    MIGRACOES,
    RepositorioSQLite,
    conectar,
    de_centavos,
    migrar_do_json,
    para_centavos,
    versao_do_esquema,
)
from orcamento.dominio.modelos import Item, Orcamento

MOMENTO = datetime(2026, 12, 7, 10, 30, 0)


@pytest.fixture
def conexao(tmp_path):
    conexao = conectar(tmp_path / "orcamentos.db")
    yield conexao
    conexao.close()


def um_orcamento(nome: str = "Teclado") -> Orcamento:
    orcamento = Orcamento()
    orcamento.adicionar(Item(nome, Decimal("120.00"), 2))
    return orcamento


def test_centavos_ida_e_volta_sem_perder_nada():
    assert para_centavos(Decimal("68.55")) == 6855
    assert de_centavos(6855) == Decimal("68.55")
    with pytest.raises(ValueError):
        para_centavos(Decimal("1.005"))


def test_conexao_pode_ser_fechada_em_outra_thread(tmp_path):
    """A API abre a conexão numa thread e pode fechá-la em outra (seção 9.3)."""
    conexao = conectar(tmp_path / "orcamentos.db")
    with ThreadPoolExecutor(1) as outra_thread:
        outra_thread.submit(conexao.close).result()  # sem ProgrammingError


def test_banco_da_versao_1_3_0_ganha_as_tabelas_novas_sem_perder_nada(tmp_path):
    """Um banco no esquema 1 (versões 1.1.0 a 1.3.0) é atualizado para o 2 ao abrir."""
    caminho = tmp_path / "orcamentos.db"
    antigo = sqlite3.connect(caminho)
    antigo.executescript(f"{MIGRACOES[0]} PRAGMA user_version = 1;")
    antigo.execute(
        "INSERT INTO orcamentos (data, subtotal_centavos, desconto_centavos,"
        " valor_final_centavos) VALUES ('2026-12-05T09:00:00', 24000, 2400, 21600)"
    )
    antigo.execute(
        "INSERT INTO itens (orcamento_id, nome, preco_centavos, quantidade)"
        " VALUES (1, 'Teclado', 12000, 2)"
    )
    antigo.commit()
    antigo.close()

    conexao = conectar(caminho)
    registro = RepositorioSQLite(conexao).buscar(1)
    assert versao_do_esquema(conexao) == 2
    assert registro is not None and registro.valor_final == Decimal("216.00")
    assert registro.cliente is None
    conexao.close()


def test_transacao_nao_grava_nada_se_algo_falhar(conexao):
    # Um gatilho (trigger) que faz toda gravação de item falhar, de propósito.
    conexao.execute(
        "CREATE TRIGGER falha BEFORE INSERT ON itens BEGIN SELECT RAISE(ABORT, 'falha'); END"
    )
    with pytest.raises(sqlite3.IntegrityError):
        RepositorioSQLite(conexao).salvar(um_orcamento(), MOMENTO)
    assert conexao.execute("SELECT COUNT(*) FROM orcamentos").fetchone()[0] == 0


def test_nome_malicioso_e_guardado_como_texto_comum(conexao):
    nome = "Robert'); DROP TABLE itens;--"
    repositorio = RepositorioSQLite(conexao)
    numero = repositorio.salvar(um_orcamento(nome), MOMENTO)
    registro = repositorio.buscar(numero)
    assert registro is not None and registro.itens[0].nome == nome


def test_migrar_do_json_leva_o_historico_uma_unica_vez(tmp_path, conexao):
    caminho_json = tmp_path / "historico.json"
    caminho_json.write_text(
        json.dumps(
            [
                {
                    "data": "2026-12-04T10:30:00",
                    "itens": [{"nome": "Mouse", "preco": "75.50", "quantidade": 2}],
                    "subtotal": "151.00",
                    "desconto": "0.00",
                    "valor_final": "151.00",
                }
            ]
        ),
        encoding="utf-8",
    )
    assert migrar_do_json(conexao, caminho_json) == 1
    assert not caminho_json.exists()
    assert len(list(tmp_path.glob("historico.migrado-*.json"))) == 1
    assert migrar_do_json(conexao, caminho_json) == 0
    assert RepositorioSQLite(conexao).listar()[0].itens[0].nome == "Mouse"


# --- Capítulo 19: clientes ---


def test_contato_fica_cifrado_dentro_do_arquivo(tmp_path):
    from cryptography.fernet import Fernet

    from orcamento.adaptadores.cifra import Cifra
    from orcamento.adaptadores.sqlite import RepositorioClientesSQLite
    from orcamento.dominio.clientes import DadosDoCliente

    caminho = tmp_path / "orcamentos.db"
    conexao = conectar(caminho)
    clientes = RepositorioClientesSQLite(conexao, Cifra(Fernet(Fernet.generate_key())))
    clientes.incluir(DadosDoCliente("Maria Exemplo", "maria@example.com"), MOMENTO)
    conexao.close()

    conteudo = caminho.read_bytes()
    assert b"Maria Exemplo" in conteudo  # o nome não é cifrado (seção 13.3)
    assert b"maria@example.com" not in conteudo


def test_chave_errada_nao_abre_o_contato(conexao):
    from cryptography.fernet import Fernet

    from orcamento.adaptadores.cifra import Cifra, ErroDeChave
    from orcamento.adaptadores.sqlite import RepositorioClientesSQLite
    from orcamento.dominio.clientes import DadosDoCliente

    certa = RepositorioClientesSQLite(conexao, Cifra(Fernet(Fernet.generate_key())))
    numero = certa.incluir(DadosDoCliente("Maria", "maria@example.com"), MOMENTO)
    errada = RepositorioClientesSQLite(conexao, Cifra(Fernet(Fernet.generate_key())))
    with pytest.raises(ErroDeChave):
        errada.buscar(numero)


def test_apagar_o_cliente_direto_no_banco_desliga_os_orcamentos(conexao):
    """ON DELETE SET NULL: mesmo um DELETE feito à mão não deixa ligação quebrada."""
    conexao.execute(
        "INSERT INTO clientes (nome, contato_cifrado, cadastrado_em, atualizado_em)"
        " VALUES ('Maria', x'00', '2026-12-07', '2026-12-07')"
    )
    repositorio = RepositorioSQLite(conexao)
    numero = repositorio.salvar(um_orcamento(), MOMENTO, cliente=1)
    with conexao:
        conexao.execute("DELETE FROM clientes WHERE id = 1")
    registro = repositorio.buscar(numero)
    assert registro is not None and registro.cliente is None
