"""Relatórios do Calculador de Orçamento (Capítulo 25).

    python -m orcamento.relatorio mensal [--saida PASTA]   resumo por mês: CSV, planilha e gráfico
    python -m orcamento.relatorio corrigir NUMERO          valor de um orçamento corrigido pelo IPCA

A opção --dados PASTA (antes da tarefa) escolhe a pasta do banco. Sem ela, vale a
variável ORCAMENTO_DADOS ou ~/.orcamento, como no resto do projeto. Uma tarefa
agendada não enxerga as variáveis definidas no terminal: por isso a opção existe.

Depois de instalado, o mesmo programa também responde pelo nome orcamento-relatorio.
Os relatórios não têm dados pessoais: só datas e valores.
"""

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from orcamento.adaptadores.arquivos import numero_brasileiro, pasta_de_dados
from orcamento.adaptadores.sqlite import NOME_BANCO, RepositorioSQLite, conectar

registro = logging.getLogger("orcamento.relatorio")


def mensal(dados: Path, saida: Path) -> int:
    try:
        from orcamento.adaptadores.analise import (
            exportar_csv,
            exportar_grafico,
            exportar_planilha,
            resumo_mensal,
            tabela_de_orcamentos,
        )
    except ImportError as erro:  # pandas, matplotlib e openpyxl são opcionais
        print(f"Falta um pacote de análise ({erro.name}). Instale com:")
        print('    python -m pip install "orcamento[analise]"')
        return 1

    conexao = conectar(dados / NOME_BANCO)
    try:
        resumo = resumo_mensal(tabela_de_orcamentos(conexao))
    finally:
        conexao.close()
    exportar_csv(resumo, saida / "resumo-mensal.csv")
    exportar_planilha(resumo, saida / "resumo-mensal.xlsx")
    exportar_grafico(resumo, saida / "resumo-mensal.png")
    registro.info("Resumo mensal gravado: %d mês(es).", len(resumo))
    print(f"Resumo de {len(resumo)} mês(es) gravado em {saida}")
    return 0


def corrigir(dados: Path, numero: int, hoje: date) -> int:
    from orcamento.adaptadores.bcb import ErroDaFonte, ErroTemporario, FonteIPCA
    from orcamento.aplicacao.correcao import ServicoDeCorrecao

    conexao = conectar(dados / NOME_BANCO)
    try:
        servico = ServicoDeCorrecao(RepositorioSQLite(conexao), FonteIPCA())
        try:
            correcao = servico.corrigir_orcamento(numero, hoje)
        except (ErroTemporario, ErroDaFonte) as erro:
            print(f"Não foi possível consultar o IPCA agora: {erro}")
            return 1
    finally:
        conexao.close()
    if correcao is None:
        print(f"O orçamento nº {numero} não existe.")
        return 1
    print(f"Orçamento nº {correcao.numero}, de {correcao.data:%d/%m/%Y}")
    print(f"Valor da época:  R$ {numero_brasileiro(correcao.original)}")
    if correcao.primeiro_mes is None or correcao.ultimo_mes is None:
        print("Ainda não há IPCA publicado depois do mês do orçamento.")
        return 0
    variacao = numero_brasileiro((correcao.fator - 1) * 100)
    periodo = f"{correcao.primeiro_mes:%m/%Y} a {correcao.ultimo_mes:%m/%Y}"
    print(f"IPCA de {periodo}: {variacao}% acumulado")
    print(f"Valor corrigido: R$ {numero_brasileiro(correcao.corrigido)}")
    return 0


def main(argumentos: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    logging.getLogger("matplotlib").setLevel(logging.WARNING)  # só os avisos da biblioteca
    leitor = argparse.ArgumentParser(prog="orcamento-relatorio")
    leitor.add_argument("--dados", type=Path, help="pasta do banco de dados")
    tarefas = leitor.add_subparsers(dest="tarefa", required=True)
    tarefa_mensal = tarefas.add_parser("mensal", help="resumo por mês: CSV, planilha e gráfico")
    tarefa_mensal.add_argument("--saida", type=Path, default=Path("relatorios"))
    tarefa_corrigir = tarefas.add_parser("corrigir", help="corrige um orçamento pelo IPCA")
    tarefa_corrigir.add_argument("numero", type=int)
    lidos = leitor.parse_args(argumentos)
    dados = lidos.dados or pasta_de_dados()
    if lidos.tarefa == "mensal":
        return mensal(dados, lidos.saida)
    return corrigir(dados, lidos.numero, date.today())


if __name__ == "__main__":
    sys.exit(main())
