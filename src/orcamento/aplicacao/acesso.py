"""Contas dos atendentes: cadastro e entrada com senha (Capítulo 19).

O sistema nunca guarda a senha. Guarda só o hash, feito por um algoritmo
lento de propósito (Argon2, no adaptador). Na entrada, o hash é refeito
com a senha digitada e comparado.
"""

from orcamento.aplicacao.portas import GuardaSenhas, RepositorioAtendentes

TAMANHO_MINIMO_SENHA = 12
TAMANHO_MAXIMO_SENHA = 128


def conferir_usuario(usuario: str) -> str:
    limpo = usuario.strip().lower()
    if not (3 <= len(limpo) <= 30 and limpo.isascii() and limpo.replace(".", "").isalnum()):
        raise ValueError("O usuário deve ter de 3 a 30 letras, números ou pontos.")
    return limpo


def conferir_senha(usuario: str, senha: str) -> None:
    if not TAMANHO_MINIMO_SENHA <= len(senha) <= TAMANHO_MAXIMO_SENHA:
        raise ValueError(
            f"A senha deve ter de {TAMANHO_MINIMO_SENHA} a {TAMANHO_MAXIMO_SENHA} caracteres."
        )
    if usuario in senha.lower():
        raise ValueError("A senha não pode conter o nome do usuário.")


class ServicoDeAcesso:
    def __init__(self, atendentes: RepositorioAtendentes, senhas: GuardaSenhas) -> None:
        self._atendentes = atendentes
        self._senhas = senhas

    def cadastrar(self, usuario: str, senha: str) -> str:
        """Cria a conta (ValueError se o usuário ou a senha não servem)."""
        usuario = conferir_usuario(usuario)
        conferir_senha(usuario, senha)
        if self._atendentes.hash_da_senha(usuario) is not None:
            raise ValueError(f"O usuário {usuario} já existe.")
        self._atendentes.incluir(usuario, self._senhas.gerar_hash(senha))
        return usuario

    def entrar(self, usuario: str, senha: str) -> str | None:
        """Devolve o usuário se a senha confere; None, sem dizer o motivo, se não."""
        try:
            usuario = conferir_usuario(usuario)
        except ValueError:
            return None
        guardado = self._atendentes.hash_da_senha(usuario)
        # Mesmo sem a conta (guardado None), a senha passa pela conferência: assim a
        # resposta demora o mesmo tempo, e ninguém descobre quais usuários existem.
        if not self._senhas.conferir(guardado, senha) or guardado is None:
            return None
        if self._senhas.precisa_refazer(guardado):
            self._atendentes.trocar_hash(usuario, self._senhas.gerar_hash(senha))
        return usuario
