"""Calculador de Orçamento - versão 1.0.0: ponto de entrada (python -m orcamento)."""

from datetime import datetime
from pathlib import Path

from orcamento.armazenamento import (
    NOME_HISTORICO,
    NOME_RELATORIO,
    carregar_historico,
    exportar_csv,
    montar_registro,
    pasta_de_dados,
    salvar_orcamento,
)
from orcamento.calculos import calcular_desconto, calcular_subtotal
from orcamento.interface_cli import (
    escolher_opcao,
    ler_itens,
    mostrar_historico,
    mostrar_recibo,
    perguntar_sim_ou_nao,
)


def novo_orcamento(caminho_historico: Path) -> None:
    """Lê os itens, mostra o recibo e, se o usuário quiser, salva no histórico."""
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
            salvar_orcamento(registro, caminho_historico)
        except ValueError as aviso:
            print(aviso)
            salvar_orcamento(registro, caminho_historico)
        except OSError as erro:
            print(f"Não foi possível salvar o orçamento: {erro}")
            return
        print(f"Orçamento salvo em {caminho_historico}")


def ver_historico(caminho_historico: Path) -> None:
    try:
        mostrar_historico(carregar_historico(caminho_historico))
    except ValueError as aviso:
        print(aviso)


def exportar(caminho_historico: Path, caminho_relatorio: Path) -> None:
    try:
        historico = carregar_historico(caminho_historico)
    except ValueError as aviso:
        print(aviso)
        return
    if len(historico) == 0:
        print("O histórico está vazio: não há o que exportar.")
        return
    try:
        exportar_csv(historico, caminho_relatorio)
    except OSError as erro:
        print(f"Não foi possível exportar: {erro}")
        return
    print(f"Planilha gerada em {caminho_relatorio}")


def main() -> None:
    pasta = pasta_de_dados()
    caminho_historico = pasta / NOME_HISTORICO
    caminho_relatorio = pasta / NOME_RELATORIO

    print("=== Calculador de Orçamento ===")
    try:
        while True:
            opcao = escolher_opcao()
            if opcao == "1":
                novo_orcamento(caminho_historico)
            elif opcao == "2":
                ver_historico(caminho_historico)
            elif opcao == "3":
                exportar(caminho_historico, caminho_relatorio)
            elif opcao == "0":
                print("Até logo!")
                break
            else:
                print("Opção inválida.")
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma encerrado.")


if __name__ == "__main__":
    main()
