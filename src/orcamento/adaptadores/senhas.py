"""Adaptador de senhas com Argon2id, pela biblioteca argon2-cffi (Capítulo 19).

O PasswordHasher já sorteia um sal novo para cada senha e guarda, dentro do
próprio texto do hash, o algoritmo, os parâmetros e o sal. Por isso basta
uma coluna no banco.
"""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


class GuardaSenhasArgon2:
    def __init__(self, hasher: PasswordHasher | None = None) -> None:
        self._hasher = hasher or PasswordHasher()  # parâmetros padrão da biblioteca
        # Hash de uma senha qualquer, para conferir quando a conta não existe.
        self._hash_falso = self._hasher.hash("senha-que-ninguem-usa")

    def gerar_hash(self, senha: str) -> str:
        return self._hasher.hash(senha)

    def conferir(self, hash_da_senha: str | None, senha: str) -> bool:
        try:
            self._hasher.verify(hash_da_senha or self._hash_falso, senha)
        except (VerificationError, InvalidHashError, UnicodeEncodeError):
            return False  # senha errada ou hash estragado: nunca deixa passar
        return hash_da_senha is not None

    def precisa_refazer(self, hash_da_senha: str) -> bool:
        return self._hasher.check_needs_rehash(hash_da_senha)
