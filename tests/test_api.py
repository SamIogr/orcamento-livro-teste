"""Testes da API: requisições HTTP de verdade, sem abrir porta de rede.

A dependência obter_servico é trocada por um serviço com o repositório em
memória: a API é testada sem banco de dados. O último teste usa o SQLite.
"""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from orcamento.adaptadores.api import app, obter_servico
from orcamento.adaptadores.memoria import RepositorioEmMemoria
from orcamento.aplicacao.servicos import ServicoDeOrcamentos

CABO = {"nome": "Cabo HDMI", "preco": "68.55", "quantidade": 3}


@pytest.fixture
def cliente():
    servico = ServicoDeOrcamentos(
        RepositorioEmMemoria(), relogio=lambda: datetime(2026, 12, 7, 10, 30, 0)
    )
    app.dependency_overrides[obter_servico] = lambda: servico
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_desconto_por_parametro_de_consulta(cliente):
    resposta = cliente.get("/api/v1/desconto", params={"subtotal": "250.00"})
    assert resposta.status_code == 200
    assert resposta.json() == {"subtotal": "250.00", "desconto": "25.00"}


def test_desconto_recusa_subtotal_negativo_ou_texto(cliente):
    assert cliente.get("/api/v1/desconto", params={"subtotal": "-1"}).status_code == 422
    assert cliente.get("/api/v1/desconto", params={"subtotal": "abc"}).status_code == 422


def test_calculo_nao_salva_nada(cliente):
    resposta = cliente.post("/api/v1/orcamentos/calculo", json={"itens": [CABO]})
    assert resposta.json() == {
        "unidades": 3,
        "subtotal": "205.65",
        "desconto": "20.57",
        "valor_final": "185.08",
    }
    assert cliente.get("/api/v1/orcamentos").json() == []


def test_criar_devolve_201_location_e_o_orcamento(cliente):
    resposta = cliente.post("/api/v1/orcamentos", json={"itens": [CABO]})
    assert resposta.status_code == 201
    assert resposta.headers["location"] == "/api/v1/orcamentos/1"
    corpo = resposta.json()
    assert corpo["numero"] == 1
    assert corpo["data"] == "2026-12-07T10:30:00"
    assert corpo["itens"] == [CABO]
    assert corpo["valor_final"] == "185.08"


def test_listar_e_buscar(cliente):
    cliente.post("/api/v1/orcamentos", json={"itens": [CABO]})
    cliente.post("/api/v1/orcamentos", json={"itens": [{**CABO, "quantidade": 1}]})
    assert cliente.get("/api/v1/orcamentos").json() == [
        {"numero": 1, "data": "2026-12-07T10:30:00", "produtos": 1, "valor_final": "185.08"},
        {"numero": 2, "data": "2026-12-07T10:30:00", "produtos": 1, "valor_final": "68.55"},
    ]
    assert cliente.get("/api/v1/orcamentos/2").json()["unidades"] == 1


def test_orcamento_que_nao_existe_da_404(cliente):
    resposta = cliente.get("/api/v1/orcamentos/99")
    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Orçamento nº 99 não encontrado."}


def test_metodo_errado_da_405(cliente):
    assert cliente.delete("/api/v1/orcamentos/1").status_code == 405


@pytest.mark.parametrize(
    "item",
    [
        {**CABO, "nome": "   "},
        {**CABO, "nome": "x" * 41},
        {**CABO, "preco": "1.005"},
        {**CABO, "preco": "-1"},
        {**CABO, "quantidade": 0},
        {"nome": "Cabo HDMI", "preco": "68.55"},
    ],
)
def test_dados_invalidos_dao_422_e_nada_e_salvo(cliente, item):
    resposta = cliente.post("/api/v1/orcamentos", json={"itens": [item]})
    assert resposta.status_code == 422
    assert cliente.get("/api/v1/orcamentos").json() == []


def test_mais_vendidos(cliente):
    cliente.post("/api/v1/orcamentos", json={"itens": [CABO]})
    resposta = cliente.get("/api/v1/produtos/mais-vendidos", params={"limite": 1})
    assert resposta.json() == [{"nome": "Cabo HDMI", "unidades": 3, "total": "205.65"}]


def test_documentacao_openapi_e_gerada(cliente):
    esquema = cliente.get("/openapi.json").json()
    assert esquema["info"]["version"] == "1.10.0"
    assert "/api/v1/orcamentos/{numero}" in esquema["paths"]
    assert cliente.get("/docs").status_code == 200


def test_a_pagina_e_servida_na_raiz(cliente):
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    assert "Calculador de Orçamento" in resposta.text


def test_a_pagina_e_a_api_tem_a_politica_de_conteudo(cliente):
    for caminho in ("/", "/estilo.css", "/api/v1/orcamentos"):
        politica = cliente.get(caminho).headers["Content-Security-Policy"]
        assert "default-src 'self'" in politica
        assert "frame-ancestors 'none'" in politica


def test_a_documentacao_fica_fora_da_politica(cliente):
    # Com a política, o /docs respondia 200, mas a página ficava em branco.
    for caminho in ("/docs", "/redoc"):
        resposta = cliente.get(caminho)
        assert resposta.status_code == 200
        assert "Content-Security-Policy" not in resposta.headers


def test_a_pasta_servida_so_tem_o_que_o_navegador_usa(cliente):
    # Capítulo 29: o TypeScript e o npm moram em web-ts/, fora da pasta servida.
    for caminho in ("/package.json", "/package-lock.json", "/api.ts", "/node_modules/"):
        assert cliente.get(caminho).status_code == 404, caminho
    pagina = cliente.get("/api.js")
    assert pagina.status_code == 200
    assert "function lerTotais" in pagina.text  # o JavaScript gerado pelo tsc


def test_com_o_banco_de_verdade(tmp_path, monkeypatch):
    monkeypatch.setenv("ORCAMENTO_DADOS", str(tmp_path))
    cliente = TestClient(app)
    cliente.post("/api/v1/orcamentos", json={"itens": [CABO]})
    assert cliente.get("/api/v1/orcamentos/1").json()["valor_final"] == "185.08"
    assert (tmp_path / "orcamentos.db").exists()
