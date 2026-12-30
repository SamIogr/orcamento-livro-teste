"""Cifra dos dados guardados (Capítulo 19, camada 🔴).

O contato do cliente vai para o banco cifrado com Fernet (AES-128 em modo
CBC e HMAC-SHA256, da biblioteca cryptography). A chave não fica no banco
nem no código: vem da variável de ambiente ORCAMENTO_CHAVE. Quem copiar só
o arquivo .db leva textos ilegíveis.

Para gerar uma chave:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""

import os

from cryptography.fernet import Fernet, InvalidToken

VARIAVEL_DA_CHAVE = "ORCAMENTO_CHAVE"


class ErroDeChave(RuntimeError):
    pass


def carregar_cifra() -> "Cifra":
    chave = os.environ.get(VARIAVEL_DA_CHAVE)
    if not chave:
        raise ErroDeChave(f"Defina a variável de ambiente {VARIAVEL_DA_CHAVE} (veja cifra.py).")
    try:
        return Cifra(Fernet(chave))
    except ValueError as erro:
        raise ErroDeChave(f"A chave em {VARIAVEL_DA_CHAVE} não é uma chave Fernet.") from erro


class Cifra:
    def __init__(self, fernet: Fernet) -> None:
        self._fernet = fernet

    def cifrar(self, texto: str) -> bytes:
        return self._fernet.encrypt(texto.encode("utf-8"))

    def decifrar(self, dado: bytes) -> str:
        try:
            return self._fernet.decrypt(dado).decode("utf-8")
        except InvalidToken as erro:
            raise ErroDeChave("O dado não abre com esta chave (chave trocada?).") from erro
