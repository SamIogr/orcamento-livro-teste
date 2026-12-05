"""Conversa com o usuário pelo terminal: lê os dados e mostra o recibo."""

from decimal import Decimal

from rich.console import Console
from rich.table import Table

from orcamento.calculos import ItemDict, contar_unidades, converter_preco, converter_quantidade
from orcamento.validacao import RegistroSalvo

TAMANHO_MAXIMO_NOME = 40
ITENS_MAXIMOS = 50

console = Console()


def formatar_reais(valor: Decimal) -> str:
    """Devolve o valor no padrão brasileiro: Decimal('1234.5') -> 'R$ 1.234,50'."""
    texto = f"{valor:_.2f}".replace(".", ",").replace("_", ".")
    return f"R$ {texto}"


def ler_preco(pergunta: str) -> Decimal:
    """Pergunta até receber um preço válido."""
    while True:
        try:
            return converter_preco(input(pergunta))
        except ValueError as erro:
            print(f"  {erro}")


def ler_quantidade(pergunta: str) -> int:
    """Pergunta até receber uma quantidade válida."""
    while True:
        try:
            return converter_quantidade(input(pergunta))
        except ValueError as erro:
            print(f"  {erro}")


def ler_itens() -> list[ItemDict]:
    """Lê produtos até o usuário apertar Enter sem digitar nada."""
    itens: list[ItemDict] = []
    while len(itens) < ITENS_MAXIMOS:
        nome = input("Produto (ou Enter para terminar): ").strip()
        if nome == "":
            break
        if len(nome) > TAMANHO_MAXIMO_NOME:
            print(f"  Nome muito longo. Use até {TAMANHO_MAXIMO_NOME} caracteres.")
            continue
        preco = ler_preco(f"  Preço unitário de {nome}: ")
        quantidade = ler_quantidade(f"  Quantidade de {nome}: ")
        itens.append({"nome": nome, "preco": preco, "quantidade": quantidade})
    return itens


def mostrar_recibo(itens: list[ItemDict], subtotal: Decimal, desconto: Decimal) -> None:
    """Mostra o orçamento numa tabela, usando a biblioteca rich."""
    tabela = Table(title="ORÇAMENTO")
    tabela.add_column("Produto")
    tabela.add_column("Qtd.", justify="right")
    tabela.add_column("Preço unitário", justify="right")
    tabela.add_column("Total", justify="right")

    for item in itens:
        total_item = item["preco"] * item["quantidade"]
        tabela.add_row(
            item["nome"],
            str(item["quantidade"]),
            formatar_reais(item["preco"]),
            formatar_reais(total_item),
        )

    console.print()
    console.print(tabela)
    console.print(f"Unidades:    {contar_unidades(itens)}")
    console.print(f"Subtotal:    {formatar_reais(subtotal)}")
    console.print(f"Desconto:    {formatar_reais(desconto)}")
    console.print(f"[bold]Valor final: {formatar_reais(subtotal - desconto)}[/bold]")


def escolher_opcao() -> str:
    """Mostra o menu principal e devolve a opção digitada."""
    print()
    print("1 - Novo orçamento")
    print("2 - Ver histórico")
    print("3 - Exportar histórico para planilha (CSV)")
    print("4 - Produtos mais vendidos")
    print("0 - Sair")
    return input("Escolha uma opção: ").strip()


def perguntar_sim_ou_nao(pergunta: str) -> bool:
    """Pergunta até receber 's' ou 'n'. Devolve True para sim."""
    while True:
        resposta = input(f"{pergunta} (s/n): ").strip().lower()
        if resposta in ("s", "sim"):
            return True
        if resposta in ("n", "nao", "não"):
            return False
        print("  Responda com s ou n.")


def mostrar_historico(historico: list[RegistroSalvo]) -> None:
    """Mostra os orçamentos guardados numa tabela."""
    if len(historico) == 0:
        print("O histórico está vazio.")
        return
    tabela = Table(title="HISTÓRICO DE ORÇAMENTOS")
    tabela.add_column("Data")
    tabela.add_column("Produtos", justify="right")
    tabela.add_column("Valor final", justify="right")
    for registro in historico:
        data = registro.data.replace("T", " ")
        tabela.add_row(
            data,
            str(len(registro.itens)),
            formatar_reais(registro.valor_final),
        )
    console.print(tabela)


def mostrar_mais_vendidos(produtos: list[tuple[str, int, Decimal]]) -> None:
    """Mostra o ranking de produtos por unidades vendidas."""
    if len(produtos) == 0:
        print("Ainda não há orçamentos salvos.")
        return
    tabela = Table(title="PRODUTOS MAIS VENDIDOS")
    tabela.add_column("Produto")
    tabela.add_column("Unidades", justify="right")
    tabela.add_column("Total", justify="right")
    for nome, unidades, total in produtos:
        tabela.add_row(nome, str(unidades), formatar_reais(total))
    console.print(tabela)
