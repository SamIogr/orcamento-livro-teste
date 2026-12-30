"""A API do cadastro de clientes: sessão, controle de acesso e direitos do titular.

Usa o banco SQLite de verdade, numa pasta temporária, com uma chave de
cifra criada só para o teste. O endereço é https://testserver porque o
cookie da sessão tem o atributo Secure: por http ele não seria devolvido.
"""

import logging

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from orcamento.adaptadores.api import GUARDA_SENHAS, app
from orcamento.adaptadores.sqlite import NOME_BANCO, RepositorioAtendentesSQLite, conectar
from orcamento.aplicacao.acesso import ServicoDeAcesso

SENHA = "cavalo correto bateria grampo"
MARIA = {"nome": "Maria Exemplo", "contato": "(11) 98765-4321"}
CABO = {"nome": "Cabo HDMI", "preco": "68.55", "quantidade": 3}


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    monkeypatch.setenv("ORCAMENTO_DADOS", str(tmp_path))
    monkeypatch.setenv("ORCAMENTO_CHAVE", Fernet.generate_key().decode())
    conexao = conectar(tmp_path / NOME_BANCO)
    ServicoDeAcesso(RepositorioAtendentesSQLite(conexao), GUARDA_SENHAS).cadastrar("ana", SENHA)
    conexao.close()
    return tmp_path


@pytest.fixture
def anonimo(pasta):
    return TestClient(app, base_url="https://testserver")


@pytest.fixture
def atendente(anonimo):
    resposta = anonimo.post("/api/v1/sessao", json={"usuario": "ana", "senha": SENHA})
    assert resposta.status_code == 204
    return anonimo


def test_sem_sessao_tudo_da_401(anonimo):
    assert anonimo.get("/api/v1/clientes").status_code == 401
    assert anonimo.post("/api/v1/clientes", json=MARIA).status_code == 401
    assert anonimo.get("/api/v1/clientes/1/copia").status_code == 401
    assert anonimo.delete("/api/v1/clientes/1").status_code == 401
    assert anonimo.get("/api/v1/sessao").status_code == 401


def test_senha_errada_e_usuario_inexistente_dao_a_mesma_resposta(anonimo):
    errada = anonimo.post("/api/v1/sessao", json={"usuario": "ana", "senha": "x" * 12})
    ninguem = anonimo.post("/api/v1/sessao", json={"usuario": "bruno", "senha": SENHA})
    assert errada.status_code == ninguem.status_code == 401
    assert errada.json() == ninguem.json() == {"detail": "Usuário ou senha incorretos."}
    assert "set-cookie" not in errada.headers


def test_cookie_da_sessao_tem_os_atributos_de_seguranca(anonimo):
    resposta = anonimo.post("/api/v1/sessao", json={"usuario": "ana", "senha": SENHA})
    cookie = resposta.headers["set-cookie"]
    for atributo in ("HttpOnly", "Secure", "SameSite=strict", "Max-Age=28800", "Path=/"):
        assert atributo in cookie
    assert anonimo.get("/api/v1/sessao").json() == {"usuario": "ana"}


def test_cookie_secure_nao_volta_por_http(pasta):
    cliente = TestClient(app)  # http://testserver
    cliente.post("/api/v1/sessao", json={"usuario": "ana", "senha": SENHA})
    assert cliente.get("/api/v1/sessao").status_code == 401


def test_sair_encerra_a_sessao(atendente):
    token = atendente.cookies["sessao"]
    assert atendente.delete("/api/v1/sessao").status_code == 204
    atendente.cookies.set("sessao", token)  # mesmo guardando o cookie antigo...
    assert atendente.get("/api/v1/sessao").status_code == 401  # ...ele não vale mais


def test_cadastrar_buscar_e_listar(atendente):
    resposta = atendente.post("/api/v1/clientes", json=MARIA)
    assert resposta.status_code == 201
    assert resposta.headers["location"] == "/api/v1/clientes/1"
    assert resposta.headers["cache-control"] == "no-store"
    assert resposta.json()["contato"] == "11987654321"
    assert atendente.get("/api/v1/clientes/1").json()["nome"] == "Maria Exemplo"
    assert atendente.get("/api/v1/clientes").json() == [{"numero": 1, "nome": "Maria Exemplo"}]


def test_dados_invalidos_dao_422_com_a_mensagem(atendente):
    resposta = atendente.post("/api/v1/clientes", json={"nome": "Maria", "contato": "123"})
    assert resposta.status_code == 422
    assert "DDD" in resposta.json()["detail"]
    extra = atendente.post("/api/v1/clientes", json={**MARIA, "cpf": "123.456.789-00"})
    assert extra.status_code == 422  # campo que o cadastro não pede é recusado
    assert extra.json()["detail"][0]["type"] == "extra_forbidden"
    assert atendente.get("/api/v1/clientes").json() == []


def test_corrigir(atendente):
    atendente.post("/api/v1/clientes", json=MARIA)
    resposta = atendente.put(
        "/api/v1/clientes/1", json={"nome": "Maria Exemplo", "contato": "maria@example.com"}
    )
    assert resposta.json()["contato"] == "maria@example.com"
    assert atendente.put("/api/v1/clientes/9", json=MARIA).status_code == 404


def test_copia_dos_dados_para_o_titular(atendente):
    atendente.post("/api/v1/clientes", json=MARIA)
    atendente.post("/api/v1/clientes/1/orcamentos", json={"itens": [CABO]})
    atendente.post("/api/v1/orcamentos", json={"itens": [CABO]})  # de balcão
    resposta = atendente.get("/api/v1/clientes/1/copia")
    assert resposta.headers["content-disposition"] == 'attachment; filename="cliente-1.json"'
    copia = resposta.json()
    assert copia["cliente"]["contato"] == "11987654321"
    assert [o["numero"] for o in copia["orcamentos"]] == [1]
    assert copia["tratamento"]["base_legal"].startswith("LGPD, art. 7º, V")


def test_eliminar_mantem_o_orcamento_sem_a_pessoa(atendente):
    atendente.post("/api/v1/clientes", json=MARIA)
    atendente.post("/api/v1/clientes/1/orcamentos", json={"itens": [CABO]})
    assert atendente.delete("/api/v1/clientes/1").status_code == 204
    assert atendente.get("/api/v1/clientes/1").status_code == 404
    assert atendente.get("/api/v1/orcamentos/1").json()["valor_final"] == "185.08"
    assert atendente.delete("/api/v1/clientes/1").status_code == 404


def test_orcamento_para_cliente_que_nao_existe_da_404(atendente):
    resposta = atendente.post("/api/v1/clientes/7/orcamentos", json={"itens": [CABO]})
    assert resposta.status_code == 404
    assert atendente.get("/api/v1/orcamentos").json() == []


def test_registro_de_eventos_nao_tem_dados_pessoais(atendente, caplog):
    caplog.set_level(logging.INFO, logger="orcamento")
    atendente.post("/api/v1/clientes", json=MARIA)
    atendente.get("/api/v1/clientes/1/copia")
    atendente.delete("/api/v1/clientes/1")
    atendente.post("/api/v1/sessao", json={"usuario": "ana", "senha": "senha errada!!"})
    texto = caplog.text
    assert "Cliente nº 1 cadastrado por ana." in texto
    assert "Cliente nº 1 eliminado por ana." in texto
    assert "Entrada recusada." in texto
    for dado in ("Maria", "98765", "senha errada"):
        assert dado not in texto


def test_sem_a_chave_o_cadastro_fica_indisponivel(atendente, monkeypatch):
    monkeypatch.delenv("ORCAMENTO_CHAVE")
    resposta = atendente.get("/api/v1/clientes")
    assert resposta.status_code == 503
    assert resposta.json() == {"detail": "O cadastro de clientes está indisponível."}
    assert atendente.post("/api/v1/orcamentos/calculo", json={"itens": [CABO]}).status_code == 200
