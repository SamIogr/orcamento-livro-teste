"""Senhas com Argon2id e a entrada dos atendentes (Capítulo 19)."""

import pytest
from argon2 import PasswordHasher

from orcamento.adaptadores.memoria import RepositorioAtendentesEmMemoria
from orcamento.adaptadores.senhas import GuardaSenhasArgon2
from orcamento.aplicacao.acesso import ServicoDeAcesso

SENHA = "cavalo correto bateria grampo"


@pytest.fixture(scope="module")
def senhas():
    return GuardaSenhasArgon2()


@pytest.fixture
def acesso(senhas):
    return ServicoDeAcesso(RepositorioAtendentesEmMemoria(), senhas)


def test_o_hash_guarda_algoritmo_parametros_e_sal(senhas):
    um = senhas.gerar_hash(SENHA)
    outro = senhas.gerar_hash(SENHA)
    assert um.startswith("$argon2id$v=19$m=65536,t=3,p=4$")
    assert um != outro  # sal diferente a cada vez
    assert SENHA not in um
    assert senhas.conferir(um, SENHA) and senhas.conferir(outro, SENHA)
    assert not senhas.conferir(um, SENHA.upper())


def test_hash_inexistente_ou_estragado_nao_passa(senhas):
    assert senhas.conferir(None, SENHA) is False
    assert senhas.conferir("texto que não é hash", SENHA) is False


def test_cadastrar_e_entrar(acesso):
    assert acesso.cadastrar(" Maria.Exemplo ", SENHA) == "maria.exemplo"
    assert acesso.entrar("maria.exemplo", SENHA) == "maria.exemplo"
    assert acesso.entrar("MARIA.EXEMPLO", SENHA) == "maria.exemplo"
    assert acesso.entrar("maria.exemplo", "senha errada qualquer") is None
    assert acesso.entrar("joao", SENHA) is None
    assert acesso.entrar("", SENHA) is None


@pytest.mark.parametrize(
    ("usuario", "senha"),
    [
        ("maria", "curta"),
        ("maria", "x" * 129),
        ("maria", "senha-da-maria-123"),
        ("ma", SENHA),
        ("maria exemplo", SENHA),
    ],
)
def test_cadastro_recusa_usuario_ou_senha_fracos(acesso, usuario, senha):
    with pytest.raises(ValueError):
        acesso.cadastrar(usuario, senha)


def test_usuario_repetido_e_recusado(acesso):
    acesso.cadastrar("maria", SENHA)
    with pytest.raises(ValueError):
        acesso.cadastrar("Maria", SENHA)


def test_hash_antigo_e_refeito_na_entrada(senhas):
    """Quando os parâmetros mudam, cada senha ganha o hash novo no próximo acerto."""
    atendentes = RepositorioAtendentesEmMemoria()
    fraco = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1)
    atendentes.incluir("maria", fraco.hash(SENHA))
    acesso = ServicoDeAcesso(atendentes, senhas)
    assert acesso.entrar("maria", SENHA) == "maria"
    assert atendentes.hash_da_senha("maria").startswith("$argon2id$v=19$m=65536,t=3,p=4$")
