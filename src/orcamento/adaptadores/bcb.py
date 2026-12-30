"""Adaptador do Banco Central: o IPCA pela API do SGS (Capítulo 25).

SGS é o Sistema Gerenciador de Séries Temporais do Banco Central. A série
433 é o IPCA, a variação mensal da inflação oficial, em porcentagem.
A API é pública e não pede chave de acesso.
"""

import json
import logging
import random
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import TypeVar

from orcamento.aplicacao.correcao import IndiceMensal

URL_SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados"
SERIE_IPCA = 433

registro = logging.getLogger("orcamento.bcb")

T = TypeVar("T")


class ErroTemporario(Exception):
    """Uma falha que pode passar sozinha: rede fora, tempo esgotado, servidor ocupado."""


class ErroDaFonte(Exception):
    """Uma falha que não passa tentando de novo: pedido errado ou resposta estragada."""


class SemDados(ErroDaFonte):
    """HTTP 404: o SGS responde assim quando o período não tem nenhum mês publicado."""


# 429: pedidos demais; 500, 502, 503 e 504: problema passageiro do lado do servidor.
CODIGOS_TEMPORARIOS = {429, 500, 502, 503, 504}


def com_novas_tentativas(
    funcao: Callable[[], T],
    tentativas: int = 4,
    espera_inicial: float = 1.0,
    dormir: Callable[[float], None] = time.sleep,
) -> T:
    """Chama a função; se der ErroTemporario, espera e tenta de novo.

    A espera dobra a cada falha (1 s, 2 s, 4 s...) e ganha um sorteio de até
    metade do tempo, para que muitos programas não voltem todos juntos.
    Só serve para operações que podem ser repetidas sem efeito a mais.
    """
    for tentativa in range(1, tentativas + 1):
        try:
            return funcao()
        except ErroTemporario as erro:
            if tentativa == tentativas:
                raise
            espera = espera_inicial * 2 ** (tentativa - 1)
            espera += random.uniform(0, espera / 2)
            registro.warning(
                "Tentativa %d de %d falhou (%s). Nova tentativa em %.1f s.",
                tentativa,
                tentativas,
                erro,
                espera,
            )
            dormir(espera)
    raise AssertionError("inalcançável")  # pragma: no cover


def ler_json(url: str, tempo_limite: float) -> object:
    pedido = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "orcamento/1.10.0"}
    )
    try:
        with urllib.request.urlopen(pedido, timeout=tempo_limite) as resposta:
            return json.load(resposta)
    except urllib.error.HTTPError as erro:
        if erro.code in CODIGOS_TEMPORARIOS:
            raise ErroTemporario(f"HTTP {erro.code}") from erro
        if erro.code == 404:
            raise SemDados("Nenhum valor no período.") from erro
        raise ErroDaFonte(f"HTTP {erro.code}") from erro
    except (urllib.error.URLError, TimeoutError) as erro:
        raise ErroTemporario(str(erro)) from erro
    except ValueError as erro:  # json.JSONDecodeError é um ValueError
        raise ErroDaFonte("A resposta não é um JSON válido.") from erro


def converter(dados: object) -> list[IndiceMensal]:
    """[{"data": "01/01/2025", "valor": "0.16"}, ...] -> lista de IndiceMensal."""
    if not isinstance(dados, list):
        raise ErroDaFonte("Era esperada uma lista de meses.")
    indices = []
    for linha in dados:
        try:
            mes = datetime.strptime(linha["data"], "%d/%m/%Y").date()
            indices.append(IndiceMensal(mes=mes, variacao=Decimal(linha["valor"])))
        except (KeyError, TypeError, ValueError, InvalidOperation) as erro:
            raise ErroDaFonte(f"Linha inesperada na resposta: {linha!r}") from erro
    return indices


class FonteIPCA:
    """Cumpre a porta FonteDeIndices buscando o IPCA no Banco Central."""

    def __init__(
        self,
        url: str = URL_SGS.format(serie=SERIE_IPCA),
        tempo_limite: float = 10.0,
        tentativas: int = 4,
        dormir: Callable[[float], None] = time.sleep,
    ) -> None:
        self._url = url
        self._tempo_limite = tempo_limite
        self._tentativas = tentativas
        self._dormir = dormir

    def variacoes(self, inicio: date, fim: date) -> list[IndiceMensal]:
        url = f"{self._url}?formato=json&dataInicial={inicio:%d/%m/%Y}&dataFinal={fim:%d/%m/%Y}"
        try:
            dados = com_novas_tentativas(
                lambda: ler_json(url, self._tempo_limite),
                tentativas=self._tentativas,
                dormir=self._dormir,
            )
        except SemDados:
            return []  # por exemplo: o mês atual, que o IBGE ainda não divulgou
        return converter(dados)
