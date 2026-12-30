"""Análise do histórico: pandas, planilha e gráfico (Capítulo 25).

Este adaptador lê o banco direto, com SQL, porque a análise olha muitos
orçamentos de uma vez e só precisa dos totais, não dos objetos do domínio.
O dinheiro continua em centavos inteiros até a hora de mostrar.
"""

import os
import sqlite3
import tempfile
from collections.abc import Callable
from pathlib import Path

import pandas as pd

COLUNAS_DO_RESUMO = ["mes", "orcamentos", "total_centavos", "media_centavos", "com_desconto"]


def tabela_de_orcamentos(conexao: sqlite3.Connection) -> pd.DataFrame:
    """Uma linha por orçamento: número, data e os valores em centavos."""
    tabela = pd.read_sql_query(
        "SELECT id AS numero, data, subtotal_centavos, desconto_centavos,"
        " valor_final_centavos FROM orcamentos ORDER BY id",
        conexao,
    )
    tabela["data"] = pd.to_datetime(tabela["data"], format="ISO8601")
    return tabela


def resumo_mensal(tabela: pd.DataFrame) -> pd.DataFrame:
    """Agrupa por mês: quantos orçamentos, o total, a média e quantos tiveram desconto."""
    if tabela.empty:
        return pd.DataFrame(columns=COLUNAS_DO_RESUMO)
    meses = tabela["data"].dt.strftime("%Y-%m")
    grupos = tabela.assign(mes=meses, com_desconto=tabela["desconto_centavos"] > 0).groupby("mes")
    resumo = grupos.agg(
        orcamentos=("numero", "count"),
        total_centavos=("valor_final_centavos", "sum"),
        com_desconto=("com_desconto", "sum"),
    ).reset_index()
    # Média arredondada para o centavo: divisão inteira com arredondamento "meio para cima".
    resumo["media_centavos"] = (2 * resumo["total_centavos"] + resumo["orcamentos"]) // (
        2 * resumo["orcamentos"]
    )
    return resumo[COLUNAS_DO_RESUMO]


def gravar_com_seguranca(caminho: Path, escrever: Callable[[Path], None]) -> None:
    """Escreve num arquivo temporário da mesma pasta e só então troca pelo definitivo.

    Se o programa cair no meio, o arquivo antigo continua inteiro (Capítulo 7).
    Rodar de novo apenas substitui o arquivo: a tarefa pode ser repetida.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    descritor, nome = tempfile.mkstemp(dir=caminho.parent, suffix=caminho.suffix)
    os.close(descritor)
    temporario = Path(nome)
    try:
        escrever(temporario)
        os.replace(temporario, caminho)
    except BaseException:
        temporario.unlink(missing_ok=True)
        raise


def exportar_csv(resumo: pd.DataFrame, caminho: Path) -> None:
    """CSV à brasileira (Capítulo 7): ponto e vírgula e BOM, para abrir no Excel."""
    gravar_com_seguranca(
        caminho,
        lambda temporario: resumo.to_csv(
            temporario, sep=";", index=False, encoding="utf-8-sig", lineterminator="\n"
        ),
    )


def exportar_planilha(resumo: pd.DataFrame, caminho: Path) -> None:
    """Planilha .xlsx com os valores em reais, já formatados como moeda."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    def escrever(temporario: Path) -> None:
        planilha = Workbook()
        aba = planilha.active
        assert aba is not None
        aba.title = "Resumo mensal"
        aba.append(["Mês", "Orçamentos", "Total (R$)", "Média (R$)", "Com desconto"])
        for celula in aba[1]:
            celula.font = Font(bold=True)
        for linha in resumo.itertuples(index=False):
            aba.append(
                [
                    linha.mes,
                    int(linha.orcamentos),
                    int(linha.total_centavos) / 100,
                    int(linha.media_centavos) / 100,
                    int(linha.com_desconto),
                ]
            )
        for coluna in ("C", "D"):
            for celula in aba[coluna][1:]:
                celula.number_format = '"R$" #,##0.00'
        aba.column_dimensions["C"].width = 16
        aba.column_dimensions["D"].width = 14
        aba.column_dimensions["E"].width = 14
        aba.freeze_panes = "A2"
        planilha.save(temporario)

    gravar_com_seguranca(caminho, escrever)


def exportar_grafico(resumo: pd.DataFrame, caminho: Path) -> None:
    """Gráfico de barras do total por mês, em PNG."""
    import matplotlib

    matplotlib.use("Agg")  # desenha direto no arquivo, sem abrir janela
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    def escrever(temporario: Path) -> None:
        figura, eixo = plt.subplots(figsize=(8, 4.5), dpi=100)
        try:
            eixo.bar(resumo["mes"], resumo["total_centavos"] / 100, color="#4f5d75")
            eixo.set_title("Total dos orçamentos por mês")
            eixo.set_xlabel("Mês")
            eixo.set_ylabel("Total (R$)")
            eixo.tick_params(axis="x", labelrotation=45)
            # 30000 vira "30.000": separador de milhar à brasileira.
            eixo.yaxis.set_major_formatter(
                FuncFormatter(lambda valor, _: f"{valor:,.0f}".replace(",", "."))
            )
            eixo.grid(axis="y", color="#bfc0c0", linewidth=0.6)
            eixo.set_axisbelow(True)
            figura.tight_layout()
            figura.savefig(temporario, format="png")
        finally:
            plt.close(figura)

    gravar_com_seguranca(caminho, escrever)
