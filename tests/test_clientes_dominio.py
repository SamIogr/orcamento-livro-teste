"""Regras do cadastro de clientes que moram no domínio (Capítulo 19)."""

import pytest

from orcamento.dominio.clientes import DadosDoCliente, normalizar_contato, normalizar_nome


@pytest.mark.parametrize(
    ("digitado", "guardado"),
    [
        ("(11) 98765-4321", "11987654321"),
        ("11 3333-4444", "1133334444"),
        ("  maria@Example.COM ", "maria@example.com"),
        ("Maria.Silva@example.com.br", "Maria.Silva@example.com.br"),
    ],
)
def test_contato_valido_e_normalizado(digitado, guardado):
    assert normalizar_contato(digitado) == guardado


@pytest.mark.parametrize(
    "digitado",
    [
        "98765-4321",
        "+55 11 98765-4321",
        "maria@",
        "@example.com",
        "maria@example",
        "ma ria@x.com",
        "",
        "１１９８７６５４３２１",
    ],
)
def test_contato_invalido_e_recusado(digitado):
    with pytest.raises(ValueError):
        normalizar_contato(digitado)


def test_nome_perde_espacos_repetidos_e_tem_limite():
    assert normalizar_nome("  Maria   Exemplo ") == "Maria Exemplo"
    with pytest.raises(ValueError):
        normalizar_nome("   ")
    with pytest.raises(ValueError):
        normalizar_nome("x" * 81)


def test_dados_do_cliente_so_existem_validos():
    dados = DadosDoCliente.criar(" Maria Exemplo ", "(11) 98765-4321")
    assert dados == DadosDoCliente("Maria Exemplo", "11987654321")
