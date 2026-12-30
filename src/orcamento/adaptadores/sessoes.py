"""Sessões dos atendentes, guardadas na memória do servidor (Capítulo 19).

Depois da senha certa, o servidor sorteia um código (token) e o entrega ao
navegador num cookie. A cada requisição o navegador devolve o cookie, e o
servidor procura o código aqui. Guardamos só o hash SHA-256 do código: quem
ler esta tabela não consegue usar as sessões.

Os dados somem quando o servidor reinicia: todos precisam entrar de novo.
"""

import hashlib
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta

DURACAO_DA_SESSAO = timedelta(hours=8)  # um turno de trabalho


def _resumo(token: str) -> str:
    return hashlib.sha256(token.encode("ascii", "replace")).hexdigest()


class Sessoes:
    def __init__(self, relogio: Callable[[], datetime] = datetime.now) -> None:
        self._abertas: dict[str, tuple[str, datetime]] = {}
        self._relogio = relogio

    def abrir(self, usuario: str) -> str:
        token = secrets.token_urlsafe(32)  # 32 bytes sorteados, em Base64url
        self._abertas[_resumo(token)] = (usuario, self._relogio() + DURACAO_DA_SESSAO)
        return token

    def usuario(self, token: str) -> str | None:
        """Quem é o dono do token, ou None se ele não existe ou já venceu."""
        aberta = self._abertas.get(_resumo(token))
        if aberta is None:
            return None
        usuario, vence_em = aberta
        if self._relogio() >= vence_em:
            del self._abertas[_resumo(token)]
            return None
        return usuario

    def fechar(self, token: str) -> None:
        self._abertas.pop(_resumo(token), None)
