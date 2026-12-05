"""Guarda os orçamentos num arquivo JSON e exporta relatórios em CSV.

Este módulo lê e grava arquivos, mas não conversa com o usuário:
problemas são avisados com exceções, e a interface decide o que mostrar.
"""

import csv
import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path

NOME_HISTORICO = "historico.json"
NOME_RELATORIO = "orcamentos.csv"


def pasta_de_dados():
    """Pasta onde os dados ficam guardados.

    Usa a variável de ambiente ORCAMENTO_DADOS, se ela existir;
    senão, a pasta .orcamento dentro da pasta pessoal do usuário.
    """
    pasta = os.environ.get("ORCAMENTO_DADOS")
    if pasta:
        return Path(pasta)
    return Path.home() / ".orcamento"


def montar_registro(itens, subtotal, desconto, momento):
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


def carregar_historico(caminho):
    """Lê o histórico de orçamentos. Devolve uma lista (vazia, se o arquivo não existir).

    Se o arquivo estiver corrompido, ele é guardado com outro nome (nada é apagado)
    e a função lança ValueError explicando o que aconteceu.
    """
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            return json.load(arquivo)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError:
        marca = datetime.now().strftime("%Y%m%d-%H%M%S")
        copia = caminho.with_name(f"{caminho.stem}.corrompido-{marca}.json")
        caminho.rename(copia)
        raise ValueError(
            f"O histórico estava corrompido. Ele foi guardado em {copia.name} "
            "e um histórico novo foi iniciado."
        )


def gravar_json_com_seguranca(caminho, dados):
    """Grava primeiro num arquivo temporário e só então troca pelo definitivo.

    Assim, se o programa for interrompido no meio da gravação, o arquivo
    antigo continua inteiro.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + ".tmp")
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)
    os.replace(temporario, caminho)


def salvar_orcamento(registro, caminho):
    """Acrescenta um orçamento ao histórico."""
    historico = carregar_historico(caminho)
    historico.append(registro)
    gravar_json_com_seguranca(caminho, historico)


def numero_brasileiro(texto):
    """'1234.5' -> '1234,50': número com vírgula decimal, para planilhas em português."""
    return f"{Decimal(texto):.2f}".replace(".", ",")


def exportar_csv(historico, caminho):
    """Grava um relatório com uma linha por produto de cada orçamento."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["data", "produto", "quantidade", "preco_unitario", "total_item"])
        for registro in historico:
            for item in registro["itens"]:
                total = Decimal(item["preco"]) * item["quantidade"]
                escritor.writerow(
                    [
                        registro["data"],
                        item["nome"],
                        item["quantidade"],
                        numero_brasileiro(item["preco"]),
                        numero_brasileiro(str(total)),
                    ]
                )
