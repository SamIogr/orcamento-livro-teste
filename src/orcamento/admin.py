"""Tarefas de administração da loja (Capítulo 19).

    python -m orcamento.admin atendente USUARIO   cria a conta (a senha é pedida sem eco)
    python -m orcamento.admin limpeza             aplica o prazo de guarda dos clientes

Como o __main__.py, este arquivo só monta as peças e chama os serviços.
"""

import argparse
import getpass
import logging

from orcamento.adaptadores.arquivos import pasta_de_dados
from orcamento.adaptadores.cifra import carregar_cifra
from orcamento.adaptadores.senhas import GuardaSenhasArgon2
from orcamento.adaptadores.sqlite import (
    NOME_BANCO,
    RepositorioAtendentesSQLite,
    RepositorioClientesSQLite,
    RepositorioSQLite,
    conectar,
)
from orcamento.aplicacao.acesso import ServicoDeAcesso
from orcamento.aplicacao.clientes import ServicoDeClientes

registro = logging.getLogger("orcamento.admin")


def criar_atendente(usuario: str) -> None:
    senha = getpass.getpass("Senha (mínimo 12 caracteres): ")
    if senha != getpass.getpass("Repita a senha: "):
        print("As senhas não conferem. Nada foi criado.")
        return
    conexao = conectar(pasta_de_dados() / NOME_BANCO)
    try:
        acesso = ServicoDeAcesso(RepositorioAtendentesSQLite(conexao), GuardaSenhasArgon2())
        print(f"Conta {acesso.cadastrar(usuario, senha)} criada.")
    except ValueError as erro:
        print(erro)
    finally:
        conexao.close()


def limpeza() -> None:
    conexao = conectar(pasta_de_dados() / NOME_BANCO)
    try:
        clientes = RepositorioClientesSQLite(conexao, carregar_cifra())
        servico = ServicoDeClientes(clientes, RepositorioSQLite(conexao))
        eliminados = servico.eliminar_inativos()
    finally:
        conexao.close()
    registro.info("Prazo de guarda: %d cadastro(s) eliminado(s).", len(eliminados))
    print(f"Prazo de guarda aplicado: {len(eliminados)} cadastro(s) eliminado(s).")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    leitor = argparse.ArgumentParser(prog="python -m orcamento.admin")
    tarefas = leitor.add_subparsers(dest="tarefa", required=True)
    tarefas.add_parser("atendente", help="cria a conta de um atendente").add_argument("usuario")
    tarefas.add_parser("limpeza", help="aplica o prazo de guarda dos clientes")
    argumentos = leitor.parse_args()
    if argumentos.tarefa == "atendente":
        criar_atendente(argumentos.usuario)
    else:
        limpeza()


if __name__ == "__main__":
    main()
