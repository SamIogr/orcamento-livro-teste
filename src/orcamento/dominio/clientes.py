"""O cliente da loja: só o necessário para mandar o orçamento (Capítulo 19).

O cadastro guarda duas coisas: o nome e uma forma de contato (e-mail ou
telefone). Nada de CPF, endereço ou data de nascimento: o orçamento não
precisa deles, e dado que não foi coletado não pode vazar (princípio da
necessidade, art. 6º, III, da LGPD).
"""

from dataclasses import dataclass

TAMANHO_MAXIMO_NOME_CLIENTE = 80
TAMANHO_MAXIMO_EMAIL = 254
SEPARADORES_DE_TELEFONE = " ()-."


def normalizar_nome(nome: str) -> str:
    """Tira os espaços das pontas e confere o tamanho."""
    limpo = " ".join(nome.split())
    if not 1 <= len(limpo) <= TAMANHO_MAXIMO_NOME_CLIENTE:
        raise ValueError(f"O nome deve ter de 1 a {TAMANHO_MAXIMO_NOME_CLIENTE} caracteres.")
    return limpo


def normalizar_contato(contato: str) -> str:
    """Aceita um e-mail ou um telefone com DDD e devolve a forma guardada.

    E-mail: como foi digitado, com o domínio em minúsculas.  Telefone: só os dígitos.
    "(11) 98765-4321" -> "11987654321".
    """
    texto = contato.strip()
    if "@" in texto:
        return _normalizar_email(texto)
    digitos = "".join(c for c in texto if c not in SEPARADORES_DE_TELEFONE)
    if not digitos.isdigit() or not digitos.isascii() or len(digitos) not in (10, 11):
        raise ValueError("Informe um e-mail ou um telefone com DDD (10 ou 11 dígitos).")
    return digitos


def _normalizar_email(texto: str) -> str:
    local, _, dominio = texto.rpartition("@")
    valido = (
        len(texto) <= TAMANHO_MAXIMO_EMAIL
        and local != ""
        and "@" not in local
        and "." in dominio.strip(".")
        and not any(c.isspace() for c in texto)
    )
    if not valido:
        raise ValueError("E-mail inválido.")
    return f"{local}@{dominio.lower()}"


@dataclass(frozen=True)
class DadosDoCliente:
    """Nome e contato já conferidos. Só é criado com dados válidos."""

    nome: str
    contato: str

    @classmethod
    def criar(cls, nome: str, contato: str) -> "DadosDoCliente":
        return cls(normalizar_nome(nome), normalizar_contato(contato))
