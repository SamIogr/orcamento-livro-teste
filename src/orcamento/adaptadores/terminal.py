"""Adaptador do terminal: conversa com a pessoa pelo teclado e pela tela.

Vem do interface_cli.py das versões anteriores. Agora trabalha com objetos
Item e Orcamento (Capítulo 14) e pede tudo ao ServicoDeOrcamentos.
"""

import sqlite3
from decimal import Decimal
from pathlib import Path

from rich.console import Console
from rich.table import Table

from orcamento.adaptadores.arquivos import exportar_csv
from orcamento.aplicacao.portas import OrcamentoRegistrado, ProdutoVendido
from orcamento.aplicacao.resumo import ServicoDeResumo
from orcamento.aplicacao.servicos import ServicoDeOrcamentos
from orcamento.dominio.conversoes import converter_preco, converter_quantidade
from orcamento.dominio.modelos import ITENS_MAXIMOS, TAMANHO_MAXIMO_NOME, Item, Orcamento

console = Console()


def formatar_reais(valor: Decimal) -> str:
    """Decimal('1234.5') -> 'R$ 1.234,50'."""
    texto = f"{valor:_.2f}".replace(".", ",").replace("_", ".")
    return f"R$ {texto}"


def ler_preco(pergunta: str) -> Decimal:
    while True:
        try:
            return converter_preco(input(pergunta))
        except ValueError as erro:
            print(f"  {erro}")


def ler_quantidade(pergunta: str) -> int:
    while True:
        try:
            return converter_quantidade(input(pergunta))
        except ValueError as erro:
            print(f"  {erro}")


def ler_orcamento() -> Orcamento:
    """Lê produtos até a pessoa apertar Enter sem digitar nada."""
    orcamento = Orcamento()
    while len(orcamento.itens) < ITENS_MAXIMOS:
        nome = input("Produto (ou Enter para terminar): ").strip()
        if nome == "":
            break
        if len(nome) > TAMANHO_MAXIMO_NOME:
            print(f"  Nome muito longo. Use até {TAMANHO_MAXIMO_NOME} caracteres.")
            continue
        preco = ler_preco(f"  Preço unitário de {nome}: ")
        quantidade = ler_quantidade(f"  Quantidade de {nome}: ")
        orcamento.adicionar(Item(nome, preco, quantidade))
    return orcamento


def mostrar_recibo(orcamento: Orcamento) -> None:
    tabela = Table(title="ORÇAMENTO")
    tabela.add_column("Produto")
    tabela.add_column("Qtd.", justify="right")
    tabela.add_column("Preço unitário", justify="right")
    tabela.add_column("Total", justify="right")
    for item in orcamento.itens:
        tabela.add_row(
            item.nome, str(item.quantidade), formatar_reais(item.preco), formatar_reais(item.total)
        )
    console.print()
    console.print(tabela)
    console.print(f"Unidades:    {orcamento.unidades}")
    console.print(f"Subtotal:    {formatar_reais(orcamento.subtotal)}")
    console.print(f"Desconto:    {formatar_reais(orcamento.desconto)}")
    console.print(f"[bold]Valor final: {formatar_reais(orcamento.valor_final)}[/bold]")


def perguntar_sim_ou_nao(pergunta: str) -> bool:
    while True:
        resposta = input(f"{pergunta} (s/n): ").strip().lower()
        if resposta in ("s", "sim"):
            return True
        if resposta in ("n", "nao", "não"):
            return False
        print("  Responda com s ou n.")


def mostrar_historico(historico: list[OrcamentoRegistrado]) -> None:
    if len(historico) == 0:
        print("O histórico está vazio.")
        return
    tabela = Table(title="HISTÓRICO DE ORÇAMENTOS")
    tabela.add_column("Nº", justify="right")
    tabela.add_column("Data")
    tabela.add_column("Produtos", justify="right")
    tabela.add_column("Valor final", justify="right")
    for registro in historico:
        tabela.add_row(
            str(registro.numero),
            registro.data.strftime("%d/%m/%Y %H:%M"),
            str(len(registro.itens)),
            formatar_reais(registro.valor_final),
        )
    console.print(tabela)


def mostrar_mais_vendidos(produtos: list[ProdutoVendido]) -> None:
    if len(produtos) == 0:
        print("Ainda não há orçamentos salvos.")
        return
    tabela = Table(title="PRODUTOS MAIS VENDIDOS")
    tabela.add_column("Produto")
    tabela.add_column("Unidades", justify="right")
    tabela.add_column("Total", justify="right")
    for produto in produtos:
        tabela.add_row(produto.nome, str(produto.unidades), formatar_reais(produto.total))
    console.print(tabela)


def novo_orcamento(servico: ServicoDeOrcamentos, resumo: ServicoDeResumo | None = None) -> None:
    orcamento = ler_orcamento()
    if len(orcamento.itens) == 0:
        print("Nenhum produto informado.")
        return
    for aviso in servico.conferir_precos(orcamento):
        print(
            f"  Atenção: {aviso.produto} por {formatar_reais(aviso.preco)}. "
            f"O de costume é {formatar_reais(aviso.de_costume)}. Confira a vírgula."
        )
    mostrar_recibo(orcamento)
    if resumo is not None:
        mostrar_resumo(resumo, orcamento)
    if perguntar_sim_ou_nao("Salvar este orçamento no histórico?"):
        try:
            registro = servico.registrar(orcamento)
        except sqlite3.Error as erro:
            print(f"Não foi possível salvar o orçamento: {erro}")
            return
        print(f"Orçamento nº {registro.numero} salvo.")


def mostrar_resumo(resumo: ServicoDeResumo, orcamento: Orcamento) -> None:
    resultado = resumo.resumir(orcamento)
    if resultado.texto is not None:
        print(f"Resumo (texto automático; os valores valem pelo recibo): {resultado.texto}")
    else:
        print(f"Resumo descartado: {'; '.join(resultado.problemas)}.")


def exportar(servico: ServicoDeOrcamentos, caminho: Path) -> None:
    historico = servico.listar()
    if len(historico) == 0:
        print("O histórico está vazio: não há o que exportar.")
        return
    try:
        exportar_csv(historico, caminho)
    except OSError as erro:
        print(f"Não foi possível exportar: {erro}")
        return
    print(f"Planilha gerada em {caminho}")


def escolher_opcao() -> str:
    print()
    print("1 - Novo orçamento")
    print("2 - Ver histórico")
    print("3 - Exportar histórico para planilha (CSV)")
    print("4 - Produtos mais vendidos")
    print("0 - Sair")
    return input("Escolha uma opção: ").strip()


def executar(
    servico: ServicoDeOrcamentos, caminho_relatorio: Path, resumo: ServicoDeResumo | None = None
) -> None:
    """O menu principal, até a pessoa escolher sair."""
    try:
        while True:
            opcao = escolher_opcao()
            if opcao == "1":
                novo_orcamento(servico, resumo)
            elif opcao == "2":
                mostrar_historico(servico.listar())
            elif opcao == "3":
                exportar(servico, caminho_relatorio)
            elif opcao == "4":
                mostrar_mais_vendidos(servico.mais_vendidos())
            elif opcao == "0":
                print("Até logo!")
                break
            else:
                print("Opção inválida.")
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma encerrado.")
