"""Peças de produção da API (Capítulo 33).

- Um identificador para cada pedido, devolvido no cabeçalho X-Request-ID.
- Um registro (log) em JSON por pedido, sem dados pessoais: nem IP, nem nome.
- Métricas: contagem de pedidos por rota e situação, e o tempo de resposta.
- Limite de pedidos por cliente (balde de fichas), com a resposta 429.

Nada aqui conhece orçamentos: são peças de infraestrutura, presas à API pelo
middleware de orcamento.adaptadores.api.
"""

import json
import logging
import os
import re
import threading
import time
import uuid
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

# --- Identificador do pedido ---

# Aceita o identificador que vem de fora (de um balanceador, por exemplo) só se
# ele tiver um formato seguro: letras, números e hífen. Assim ninguém escreve
# quebras de linha ou texto enorme no log pelo cabeçalho.
FORMATO_DO_ID = re.compile(r"[A-Za-z0-9-]{8,64}")


def id_do_pedido(recebido: str | None) -> str:
    if recebido and FORMATO_DO_ID.fullmatch(recebido):
        return recebido
    return uuid.uuid4().hex


# --- Registro em JSON ---


class FormatoJSON(logging.Formatter):
    """Uma linha de JSON por evento: fácil de buscar e de somar depois."""

    def format(self, evento: logging.LogRecord) -> str:
        dados: dict[str, object] = {
            "hora": datetime.fromtimestamp(evento.created, UTC).isoformat(timespec="milliseconds"),
            "nivel": evento.levelname,
            "evento": evento.getMessage(),
        }
        campos = getattr(evento, "campos", None)
        if isinstance(campos, dict):
            dados.update(campos)
        if evento.exc_info:
            dados["erro"] = self.formatException(evento.exc_info)
        return json.dumps(dados, ensure_ascii=False)


def configurar_registro() -> None:
    """Com ORCAMENTO_LOG=json, os registros saem em JSON; sem ela, em texto."""
    saida = logging.StreamHandler()
    if os.environ.get("ORCAMENTO_LOG") == "json":
        saida.setFormatter(FormatoJSON())
    else:
        saida.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    raiz = logging.getLogger()
    raiz.handlers = [saida]
    raiz.setLevel(logging.INFO)


# --- Métricas ---

AMOSTRAS_POR_ROTA = 1000


@dataclass(frozen=True)
class Resumo:
    pedidos: int
    erros: int
    mediana_ms: float
    p95_ms: float


def _quantil(valores: list[float], q: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    posicao = min(len(ordenados) - 1, round(q * (len(ordenados) - 1)))
    return ordenados[posicao]


class Metricas:
    """Contadores na memória do processo. Cada processo tem os seus."""

    def __init__(self) -> None:
        self._trava = threading.Lock()
        self._pedidos: Counter[tuple[str, str, int]] = Counter()
        self._duracoes: dict[str, deque[float]] = {}

    def registrar(self, metodo: str, rota: str, situacao: int, ms: float) -> None:
        with self._trava:
            self._pedidos[(metodo, rota, situacao)] += 1
            fila = self._duracoes.setdefault(rota, deque(maxlen=AMOSTRAS_POR_ROTA))
            fila.append(ms)

    def resumo(self) -> Resumo:
        with self._trava:
            pedidos = sum(self._pedidos.values())
            erros = sum(n for (_, _, s), n in self._pedidos.items() if s >= 500)
            todas = [ms for fila in self._duracoes.values() for ms in fila]
        return Resumo(pedidos, erros, _quantil(todas, 0.5), _quantil(todas, 0.95))

    def texto(self) -> str:
        """No formato de texto que o Prometheus sabe ler."""
        linhas = [
            "# HELP orcamento_pedidos_total Pedidos atendidos, por rota e situação.",
            "# TYPE orcamento_pedidos_total counter",
        ]
        with self._trava:
            for (metodo, rota, situacao), n in sorted(self._pedidos.items()):
                linhas.append(
                    f'orcamento_pedidos_total{{metodo="{metodo}",rota="{rota}",'
                    f'situacao="{situacao}"}} {n}'
                )
            duracoes = {rota: list(fila) for rota, fila in self._duracoes.items()}
        linhas += [
            "# HELP orcamento_duracao_ms Tempo de resposta dos últimos pedidos, em ms.",
            "# TYPE orcamento_duracao_ms summary",
        ]
        for rota, valores in sorted(duracoes.items()):
            for q in (0.5, 0.95):
                linhas.append(
                    f'orcamento_duracao_ms{{rota="{rota}",quantile="{q}"}} '
                    f"{_quantil(valores, q):.1f}"
                )
        return "\n".join(linhas) + "\n"


# --- Limite de pedidos por cliente ---

CLIENTES_GUARDADOS = 10_000


class LimiteDePedidos:
    """Balde de fichas: cada cliente tem até `por_minuto` fichas.

    Cada pedido gasta uma ficha, e as fichas voltam aos poucos, à taxa de
    `por_minuto` a cada 60 segundos. Sem ficha, o pedido é recusado.
    """

    def __init__(self, por_minuto: int, relogio: Callable[[], float] = time.monotonic) -> None:
        self.por_minuto = por_minuto
        self._taxa = por_minuto / 60
        self._relogio = relogio
        self._trava = threading.Lock()
        self._baldes: dict[str, tuple[float, float]] = {}  # cliente: (fichas, quando)

    def permitir(self, cliente: str) -> float:
        """Devolve 0 se o pedido pode seguir; senão, quantos segundos esperar."""
        agora = self._relogio()
        with self._trava:
            fichas, quando = self._baldes.get(cliente, (float(self.por_minuto), agora))
            fichas = min(float(self.por_minuto), fichas + (agora - quando) * self._taxa)
            if fichas >= 1:
                self._baldes[cliente] = (fichas - 1, agora)
                espera = 0.0
            else:
                self._baldes[cliente] = (fichas, agora)
                espera = (1 - fichas) / self._taxa
            if len(self._baldes) > CLIENTES_GUARDADOS:
                self._esquecer_os_parados(agora)
        return espera

    def _esquecer_os_parados(self, agora: float) -> None:
        # Quem ficou parado tempo bastante para encher o balde pode ser esquecido:
        # voltaria com o balde cheio de qualquer jeito.
        cheio_depois = 60.0
        for cliente, (_, quando) in list(self._baldes.items()):
            if agora - quando > cheio_depois:
                del self._baldes[cliente]


def limite_configurado() -> LimiteDePedidos | None:
    """ORCAMENTO_LIMITE_POR_MINUTO (padrão 120); 0 desliga o limite."""
    por_minuto = int(os.environ.get("ORCAMENTO_LIMITE_POR_MINUTO", "120"))
    return LimiteDePedidos(por_minuto) if por_minuto > 0 else None
