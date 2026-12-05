"""Guarda os orçamentos num arquivo JSON e exporta relatórios em CSV.

Este módulo lê e grava arquivos, mas não conversa com o usuário:
problemas são avisados com exceções, e a interface decide o que mostrar.

Capítulo 15: type hints em todas as funções, e o histórico lido do disco
passa pela validação da Pydantic (módulo validacao.py) antes de ser usado.
"""

import csv
import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import TypedDict

from pydantic import ValidationError

from orcamento.calculos import ItemDict
from orcamento.validacao import VALIDADOR_HISTORICO, RegistroSalvo

NOME_HISTORICO = "historico.json"
NOME_RELATORIO = "orcamentos.csv"


class ItemGravado(TypedDict):
    """Um item no formato em que é gravado no JSON (preço em texto)."""

    nome: str
    preco: str
    quantidade: int


class RegistroGravado(TypedDict):
    """Um orçamento no formato em que é gravado no JSON."""

    data: str
    itens: list[ItemGravado]
    subtotal: str
    desconto: str
    valor_final: str


def pasta_de_dados() -> Path:
    """Pasta onde os dados ficam guardados.

    Usa a variável de ambiente ORCAMENTO_DADOS, se ela existir;
    senão, a pasta .orcamento dentro da pasta pessoal do usuário.
    """
    pasta = os.environ.get("ORCAMENTO_DADOS")
    if pasta:
        return Path(pasta)
    return Path.home() / ".orcamento"


def montar_registro(
    itens: list[ItemDict], subtotal: Decimal, desconto: Decimal, momento: datetime
) -> RegistroGravado:
    """Transforma um orçamento num dicionário pronto para virar JSON.

    Os valores em dinheiro viram TEXTO com duas casas ("150.00"), e não float,
    para não perder a exatidão do Decimal.
    """
    return {
        "data": momento.isoformat(timespec="seconds"),
        "itens": [
            {
                "nome": item["nome"],
                "preco": f"{item['preco']:.2f}",
                "quantidade": item["quantidade"],
            }
            for item in itens
        ],
        "subtotal": f"{subtotal:.2f}",
        "desconto": f"{desconto:.2f}",
        "valor_final": f"{subtotal - desconto:.2f}",
    }


def guardar_copia(caminho: Path, motivo: str) -> Path:
    """Renomeia o arquivo com problema (nada é apagado) e devolve o novo caminho."""
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    copia = caminho.with_name(f"{caminho.stem}.{motivo}-{marca}.json")
    caminho.rename(copia)
    return copia


def carregar_historico(caminho: Path) -> list[RegistroSalvo]:
    """Lê e valida o histórico. Devolve uma lista (vazia, se o arquivo não existir).

    Se o arquivo estiver corrompido ou tiver dados inválidos, ele é guardado com
    outro nome (nada é apagado) e a função lança ValueError explicando o que aconteceu.
    """
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError:
        copia = guardar_copia(caminho, "corrompido")
        raise ValueError(
            f"O histórico estava corrompido. Ele foi guardado em {copia.name} "
            "e um histórico novo foi iniciado."
        )

    try:
        return VALIDADOR_HISTORICO.validate_python(dados)
    except ValidationError as erro:
        copia = guardar_copia(caminho, "invalido")
        raise ValueError(
            f"O histórico tinha {erro.error_count()} dado(s) inválido(s). Ele foi guardado "
            f"em {copia.name} e um histórico novo foi iniciado."
        )


def gravar_json_com_seguranca(caminho: Path, dados: object) -> None:
    """Grava primeiro num arquivo temporário e só então troca pelo definitivo.

    Assim, se o programa for interrompido no meio da gravação, o arquivo
    antigo continua inteiro.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + ".tmp")
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)
    os.replace(temporario, caminho)


def salvar_orcamento(registro: RegistroGravado, caminho: Path) -> None:
    """Acrescenta um orçamento ao histórico."""
    historico = carregar_historico(caminho)
    dados: list[object] = [salvo.model_dump(mode="json") for salvo in historico]
    dados.append(registro)
    gravar_json_com_seguranca(caminho, dados)


def numero_brasileiro(valor: Decimal) -> str:
    """Decimal('1234.5') -> '1234,50': número com vírgula decimal, para planilhas."""
    return f"{valor:.2f}".replace(".", ",")


def exportar_csv(historico: list[RegistroSalvo], caminho: Path) -> None:
    """Grava um relatório com uma linha por produto de cada orçamento."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["data", "produto", "quantidade", "preco_unitario", "total_item"])
        for registro in historico:
            for item in registro.itens:
                escritor.writerow(
                    [
                        registro.data,
                        item.nome,
                        item.quantidade,
                        numero_brasileiro(item.preco),
                        numero_brasileiro(item.preco * item.quantidade),
                    ]
                )
