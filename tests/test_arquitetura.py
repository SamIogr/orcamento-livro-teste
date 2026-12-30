"""A regra da dependência, conferida por teste (Capítulo 18, camada 🔴).

O domínio não pode importar nada das outras camadas nem de bibliotecas de
fora. A aplicação só pode importar o domínio. Se alguém quebrar a regra
sem perceber, este teste avisa.
"""

import ast
from pathlib import Path

import pytest

PACOTE = Path(__file__).parents[1] / "src" / "orcamento"
BIBLIOTECA_PADRAO = {"decimal", "typing", "dataclasses", "datetime", "collections"}


def modulos_importados(pasta: str) -> set[str]:
    nomes: set[str] = set()
    for arquivo in (PACOTE / pasta).glob("*.py"):
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if isinstance(no, ast.Import):
                nomes.update(alias.name for alias in no.names)
            elif isinstance(no, ast.ImportFrom) and no.module:
                nomes.add(no.module)
    return nomes


@pytest.mark.parametrize(
    ("camada", "permitido"),
    [
        ("dominio", ("orcamento.dominio",)),
        ("aplicacao", ("orcamento.dominio", "orcamento.aplicacao")),
    ],
)
def test_camadas_de_dentro_nao_conhecem_as_de_fora(camada, permitido):
    for nome in modulos_importados(camada):
        raiz = nome.split(".")[0]
        assert raiz in BIBLIOTECA_PADRAO or nome.startswith(permitido), f"{camada}/ importa {nome}"
