"""Testes do adaptador do Banco Central contra um servidor falso, no próprio computador.

O servidor responde o que cada teste mandar: falhas passageiras, 404,
JSON estragado. Assim as novas tentativas são testadas sem internet.
"""

import json
import threading
from datetime import date
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from orcamento.adaptadores.bcb import (
    ErroDaFonte,
    ErroTemporario,
    FonteIPCA,
    com_novas_tentativas,
    converter,
)

RESPOSTA_BOA = json.dumps(
    [{"data": "01/09/2026", "valor": "0.82"}, {"data": "01/10/2026", "valor": "0.14"}]
)


@pytest.fixture
def servidor():
    """Um servidor HTTP local que devolve, em ordem, as respostas da lista `roteiro`."""
    estado = {"roteiro": [], "pedidos": []}

    class Atendente(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 (nome exigido pela biblioteca)
            estado["pedidos"].append(self.path)
            codigo, corpo = estado["roteiro"].pop(0)
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(corpo.encode())

        def log_message(self, *argumentos):
            pass  # silêncio nos testes

    http = ThreadingHTTPServer(("127.0.0.1", 0), Atendente)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    estado["url"] = f"http://127.0.0.1:{http.server_address[1]}/dados"
    yield estado
    http.shutdown()
    http.server_close()


def fonte(servidor, esperas):
    return FonteIPCA(url=servidor["url"], tempo_limite=2, tentativas=3, dormir=esperas.append)


def test_le_e_converte_os_meses(servidor):
    servidor["roteiro"] = [(200, RESPOSTA_BOA)]
    esperas = []
    indices = fonte(servidor, esperas).variacoes(date(2026, 9, 1), date(2026, 12, 7))
    assert [(i.mes, i.variacao) for i in indices] == [
        (date(2026, 9, 1), Decimal("0.82")),
        (date(2026, 10, 1), Decimal("0.14")),
    ]
    assert "dataInicial=01/09/2026&dataFinal=07/12/2026" in servidor["pedidos"][0]
    assert esperas == []


def test_falhas_passageiras_ganham_novas_tentativas(servidor):
    servidor["roteiro"] = [(503, "{}"), (429, "{}"), (200, RESPOSTA_BOA)]
    esperas = []
    indices = fonte(servidor, esperas).variacoes(date(2026, 9, 1), date(2026, 12, 7))
    assert len(indices) == 2
    assert len(servidor["pedidos"]) == 3
    assert 1.0 <= esperas[0] <= 1.5 and 2.0 <= esperas[1] <= 3.0  # a espera dobra, com sorteio


def test_desiste_depois_da_ultima_tentativa(servidor):
    servidor["roteiro"] = [(503, "{}")] * 3
    with pytest.raises(ErroTemporario):
        fonte(servidor, []).variacoes(date(2026, 9, 1), date(2026, 12, 7))
    assert len(servidor["pedidos"]) == 3


def test_erro_do_pedido_nao_e_repetido(servidor):
    servidor["roteiro"] = [(400, "{}")]
    with pytest.raises(ErroDaFonte):
        fonte(servidor, []).variacoes(date(2026, 9, 1), date(2026, 12, 7))
    assert len(servidor["pedidos"]) == 1


def test_404_quer_dizer_periodo_sem_dados(servidor):
    servidor["roteiro"] = [(404, '{"erro": {"statusCode": 404}}')]
    assert fonte(servidor, []).variacoes(date(2026, 12, 1), date(2026, 12, 7)) == []


def test_resposta_que_nao_e_json(servidor):
    servidor["roteiro"] = [(200, "<html>manutenção</html>")]
    with pytest.raises(ErroDaFonte):
        fonte(servidor, []).variacoes(date(2026, 9, 1), date(2026, 12, 7))


def test_servidor_fora_do_ar_e_temporario():
    esperas = []
    fora = FonteIPCA(
        url="http://127.0.0.1:9/dados", tempo_limite=1, tentativas=2, dormir=esperas.append
    )
    with pytest.raises(ErroTemporario):
        fora.variacoes(date(2026, 9, 1), date(2026, 12, 7))
    assert len(esperas) == 1


@pytest.mark.parametrize(
    "dados",
    [
        {"data": "01/09/2026"},
        [{"data": "2026-09-01", "valor": "0.82"}],
        [{"data": "01/09/2026", "valor": "x"}],
    ],
)
def test_converter_recusa_formato_inesperado(dados):
    with pytest.raises(ErroDaFonte):
        converter(dados)


def test_outros_erros_nao_ganham_novas_tentativas():
    chamadas = []

    def falha():
        chamadas.append(1)
        raise ValueError("defeito no programa")

    with pytest.raises(ValueError):
        com_novas_tentativas(falha, dormir=lambda _: None)
    assert len(chamadas) == 1
