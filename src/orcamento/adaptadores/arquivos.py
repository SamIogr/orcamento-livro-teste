"""Adaptador de arquivos: a pasta de dados, o histórico antigo em JSON e o CSV.

Vem do armazenamento.py e do validacao.py das versões anteriores. O JSON só
é lido uma vez, para levar o histórico antigo para o banco (Capítulo 16).
"""

import csv
import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from orcamento.aplicacao.portas import OrcamentoRegistrado
from orcamento.dominio.modelos import QUANTIDADE_MAXIMA

NOME_HISTORICO = "historico.json"
NOME_RELATORIO = "orcamentos.csv"


def pasta_de_dados() -> Path:
    """A pasta da variável de ambiente ORCAMENTO_DADOS ou, sem ela, ~/.orcamento."""
    pasta = os.environ.get("ORCAMENTO_DADOS")
    if pasta:
        return Path(pasta)
    return Path.home() / ".orcamento"


# --- O histórico antigo em JSON (versões 1.0.0 e anteriores) ---


class ItemSalvo(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    preco: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    quantidade: int = Field(ge=1, le=QUANTIDADE_MAXIMA)


class RegistroSalvo(BaseModel):
    data: str
    itens: list[ItemSalvo] = Field(min_length=1)
    subtotal: Decimal = Field(ge=0, decimal_places=2)
    desconto: Decimal = Field(ge=0, decimal_places=2)
    valor_final: Decimal = Field(ge=0, decimal_places=2)


VALIDADOR_HISTORICO = TypeAdapter(list[RegistroSalvo])


def guardar_copia(caminho: Path, motivo: str) -> Path:
    """Renomeia o arquivo (nada é apagado) e devolve o novo caminho."""
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    copia = caminho.with_name(f"{caminho.stem}.{motivo}-{marca}.json")
    caminho.rename(copia)
    return copia


def carregar_historico_json(caminho: Path) -> list[RegistroSalvo]:
    """Lê e valida o histórico antigo. Devolve [] se o arquivo não existir.

    Se o arquivo estiver corrompido ou tiver dados inválidos, ele é guardado com
    outro nome e a função lança ValueError explicando o que aconteceu.
    """
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError:
        copia = guardar_copia(caminho, "corrompido")
        raise ValueError(f"O histórico estava corrompido. Ele foi guardado em {copia.name}.")
    try:
        return VALIDADOR_HISTORICO.validate_python(dados)
    except ValidationError as erro:
        copia = guardar_copia(caminho, "invalido")
        raise ValueError(
            f"O histórico tinha {erro.error_count()} dado(s) inválido(s). "
            f"Ele foi guardado em {copia.name}."
        )


# --- Relatório em CSV ---


def numero_brasileiro(valor: Decimal) -> str:
    """Decimal('1234.5') -> '1234,50': número com vírgula decimal, para planilhas."""
    return f"{valor:.2f}".replace(".", ",")


def exportar_csv(registros: list[OrcamentoRegistrado], caminho: Path) -> None:
    """Grava um relatório com uma linha por produto de cada orçamento."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(
            ["numero", "data", "produto", "quantidade", "preco_unitario", "total_item"]
        )
        for registro in registros:
            for item in registro.itens:
                escritor.writerow(
                    [
                        registro.numero,
                        registro.data.isoformat(),
                        item.nome,
                        item.quantidade,
                        numero_brasileiro(item.preco),
                        numero_brasileiro(item.total),
                    ]
                )
