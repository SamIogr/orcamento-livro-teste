"""Testes das peças de produção (Capítulo 33): saúde, identificador, registro em
JSON, métricas e limite de pedidos."""

import json
import logging

import pytest
from fastapi.testclient import TestClient

from orcamento.adaptadores import api
from orcamento.adaptadores.producao import (
    FormatoJSON,
    LimiteDePedidos,
    Metricas,
    id_do_pedido,
)


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setenv("ORCAMENTO_DADOS", str(tmp_path))
    return TestClient(api.app)


def test_saude_com_o_banco_de_pe(cliente):
    resposta = cliente.get("/saude")
    assert resposta.status_code == 200
    assert resposta.json() == {"situacao": "ok", "versao": "1.10.0"}


def test_saude_com_o_banco_fora_do_ar(cliente, tmp_path, monkeypatch):
    # Uma pasta de dados que é, na verdade, um arquivo: o banco não abre.
    arquivo = tmp_path / "nao-e-pasta"
    arquivo.write_text("x")
    monkeypatch.setenv("ORCAMENTO_DADOS", str(arquivo))
    resposta = cliente.get("/saude")
    assert resposta.status_code == 503
    assert resposta.json() == {"situacao": "falha"}  # sem detalhes para quem está de fora


def test_todo_pedido_ganha_um_identificador(cliente):
    resposta = cliente.get("/saude")
    assert len(resposta.headers["X-Request-ID"]) == 32


def test_identificador_de_fora_so_se_for_seguro():
    assert id_do_pedido("balanceador-1234") == "balanceador-1234"
    assert id_do_pedido("linha\nfalsa no log") != "linha\nfalsa no log"
    assert len(id_do_pedido(None)) == 32


def test_registro_em_json_sem_ip(cliente, caplog):
    with caplog.at_level(logging.INFO, logger="orcamento.pedidos"):
        cliente.get("/api/v1/desconto", params={"subtotal": "250.00"})
    evento = next(e for e in caplog.records if e.getMessage() == "pedido")
    linha = json.loads(FormatoJSON().format(evento))
    assert linha["rota"] == "/api/v1/desconto"
    assert linha["situacao"] == 200
    assert "testclient" not in json.dumps(linha)  # o endereço do cliente não vai para o log


def test_metricas_usam_o_caminho_da_rota_e_nao_o_numero():
    m = Metricas()
    m.registrar("GET", "/api/v1/orcamentos/{numero}", 200, 12.0)
    m.registrar("GET", "/api/v1/orcamentos/{numero}", 404, 8.0)
    texto = m.texto()
    assert 'rota="/api/v1/orcamentos/{numero}",situacao="404"} 1' in texto
    assert m.resumo().pedidos == 2


def test_metricas_escondidas_sem_token(cliente, monkeypatch):
    monkeypatch.delenv("ORCAMENTO_TOKEN_METRICAS", raising=False)
    assert cliente.get("/metricas").status_code == 404
    monkeypatch.setenv("ORCAMENTO_TOKEN_METRICAS", "token-de-teste-123")
    assert cliente.get("/metricas", headers={"Authorization": "Bearer errado"}).status_code == 404
    certo = cliente.get("/metricas", headers={"Authorization": "Bearer token-de-teste-123"})
    assert certo.status_code == 200
    assert "orcamento_pedidos_total" in certo.text


def test_balde_de_fichas_recusa_e_depois_libera():
    agora = [0.0]
    limite = LimiteDePedidos(por_minuto=3, relogio=lambda: agora[0])
    assert [limite.permitir("a") for _ in range(3)] == [0, 0, 0]
    espera = limite.permitir("a")
    assert espera == pytest.approx(20.0)  # 3 fichas por minuto: uma a cada 20 s
    assert limite.permitir("b") == 0  # outro cliente tem o próprio balde
    agora[0] = 20.0
    assert limite.permitir("a") == 0


def test_api_responde_429_com_retry_after(cliente, monkeypatch):
    monkeypatch.setattr(api, "limite", LimiteDePedidos(por_minuto=2))
    situacoes = [
        cliente.get("/api/v1/desconto", params={"subtotal": "10"}).status_code for _ in range(3)
    ]
    assert situacoes == [200, 200, 429]
    recusa = cliente.get("/api/v1/desconto", params={"subtotal": "10"})
    assert int(recusa.headers["Retry-After"]) >= 1
    assert cliente.get("/saude").status_code == 200  # a saúde fica fora do limite
    assert 'rota="(limite)",situacao="429"' in api.metricas.texto()
