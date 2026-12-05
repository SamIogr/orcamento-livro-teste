"""Calculador de Orçamento - versão 1.1.0: ponto de entrada (python -m orcamento).

Capítulo 16: os orçamentos passam a ser guardados num banco de dados SQLite.
"""

import sqlite3
from datetime import datetime
from pathlib import Path

from orcamento.armazenamento import (
    NOME_HISTORICO,
    NOME_RELATORIO,
    exportar_csv,
    montar_registro,
    pasta_de_dados,
)
from orcamento.banco import (
    NOME_BANCO,
    conectar,
    listar_orcamentos,
    migrar_do_json,
    produtos_mais_vendidos,
    salvar_orcamento,
)
from orcamento.calculos import calcular_desconto, calcular_subtotal
from orcamento.interface_cli import (
    escolher_opcao,
    ler_itens,
    mostrar_historico,
    mostrar_mais_vendidos,
    mostrar_recibo,
    perguntar_sim_ou_nao,
)


def novo_orcamento(conexao: sqlite3.Connection) -> None:
    """Lê os itens, mostra o recibo e, se o usuário quiser, salva no banco."""
    itens = ler_itens()
    if len(itens) == 0:
        print("Nenhum produto informado.")
        return

    subtotal = calcular_subtotal(itens)
    desconto = calcular_desconto(subtotal)
    mostrar_recibo(itens, subtotal, desconto)

    if perguntar_sim_ou_nao("Salvar este orçamento no histórico?"):
        registro = montar_registro(itens, subtotal, desconto, datetime.now())
        try:
            numero = salvar_orcamento(conexao, registro)
        except sqlite3.Error as erro:
            print(f"Não foi possível salvar o orçamento: {erro}")
            return
        print(f"Orçamento nº {numero} salvo.")


def exportar(conexao: sqlite3.Connection, caminho_relatorio: Path) -> None:
    historico = listar_orcamentos(conexao)
    if len(historico) == 0:
        print("O histórico está vazio: não há o que exportar.")
        return
    try:
        exportar_csv(historico, caminho_relatorio)
    except OSError as erro:
        print(f"Não foi possível exportar: {erro}")
        return
    print(f"Planilha gerada em {caminho_relatorio}")


def preparar_banco(pasta: Path) -> sqlite3.Connection:
    """Abre o banco e, na primeira vez, traz o histórico antigo em JSON."""
    conexao = conectar(pasta / NOME_BANCO)
    try:
        migrados = migrar_do_json(conexao, pasta / NOME_HISTORICO)
    except ValueError as aviso:
        print(aviso)
        migrados = 0
    if migrados > 0:
        print(f"{migrados} orçamento(s) do arquivo JSON foram levados para o banco de dados.")
    return conexao


def main() -> None:
    pasta = pasta_de_dados()
    caminho_relatorio = pasta / NOME_RELATORIO

    print("=== Calculador de Orçamento ===")
    conexao = preparar_banco(pasta)
    try:
        while True:
            opcao = escolher_opcao()
            if opcao == "1":
                novo_orcamento(conexao)
            elif opcao == "2":
                mostrar_historico(listar_orcamentos(conexao))
            elif opcao == "3":
                exportar(conexao, caminho_relatorio)
            elif opcao == "4":
                mostrar_mais_vendidos(produtos_mais_vendidos(conexao))
            elif opcao == "0":
                print("Até logo!")
                break
            else:
                print("Opção inválida.")
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma encerrado.")
    finally:
        conexao.close()


if __name__ == "__main__":
    main()
