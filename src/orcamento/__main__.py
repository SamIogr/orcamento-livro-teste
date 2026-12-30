"""Calculador de Orçamento - versão 1.10.0: o programa no terminal (python -m orcamento).

Capítulo 18: este arquivo só monta as peças. Ele escolhe o adaptador do
banco (SQLite), entrega-o ao serviço e passa o serviço para o terminal.
A API (adaptadores/api.py) faz a mesma montagem, com as mesmas peças.
"""

import os

from orcamento.adaptadores.arquivos import NOME_HISTORICO, NOME_RELATORIO, pasta_de_dados
from orcamento.adaptadores.sqlite import NOME_BANCO, RepositorioSQLite, conectar, migrar_do_json
from orcamento.adaptadores.terminal import executar
from orcamento.aplicacao.resumo import ServicoDeResumo
from orcamento.aplicacao.servicos import ServicoDeOrcamentos


def montar_resumo() -> ServicoDeResumo | None:
    """O resumo com LLM só liga se a pessoa pedir: ORCAMENTO_RESUMO=claude (Capítulo 27)."""
    if os.environ.get("ORCAMENTO_RESUMO") != "claude":
        return None
    try:
        import anthropic

        from orcamento.adaptadores.redator_claude import RedatorClaude
    except ImportError:
        print('O resumo precisa do pacote anthropic: python -m pip install -e ".[llm]"')
        return None
    return ServicoDeResumo(RedatorClaude(anthropic.Anthropic()))


def main() -> None:
    pasta = pasta_de_dados()
    print("=== Calculador de Orçamento ===")
    conexao = conectar(pasta / NOME_BANCO)
    try:
        try:
            migrados = migrar_do_json(conexao, pasta / NOME_HISTORICO)
        except ValueError as aviso:
            print(aviso)
            migrados = 0
        if migrados > 0:
            print(f"{migrados} orçamento(s) do arquivo JSON foram levados para o banco de dados.")
        servico = ServicoDeOrcamentos(RepositorioSQLite(conexao))
        executar(servico, pasta / NOME_RELATORIO, montar_resumo())
    finally:
        conexao.close()


if __name__ == "__main__":
    main()
