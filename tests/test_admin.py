"""As tarefas de administração, com a digitação da senha simulada."""

from datetime import datetime

from cryptography.fernet import Fernet

from orcamento import admin
from orcamento.adaptadores.cifra import carregar_cifra
from orcamento.adaptadores.sqlite import NOME_BANCO, RepositorioClientesSQLite, conectar
from orcamento.dominio.clientes import DadosDoCliente

SENHA = "cavalo correto bateria grampo"


def test_criar_atendente(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ORCAMENTO_DADOS", str(tmp_path))
    monkeypatch.setattr(admin.getpass, "getpass", lambda _: SENHA)
    admin.criar_atendente("Ana")
    admin.criar_atendente("ana")
    assert capsys.readouterr().out.splitlines() == ["Conta ana criada.", "O usuário ana já existe."]


def test_senhas_diferentes_nao_criam_nada(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ORCAMENTO_DADOS", str(tmp_path))
    respostas = iter([SENHA, SENHA + "!"])
    monkeypatch.setattr(admin.getpass, "getpass", lambda _: next(respostas))
    admin.criar_atendente("ana")
    assert "não conferem" in capsys.readouterr().out


def test_limpeza(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ORCAMENTO_DADOS", str(tmp_path))
    monkeypatch.setenv("ORCAMENTO_CHAVE", Fernet.generate_key().decode())
    conexao = conectar(tmp_path / NOME_BANCO)
    clientes = RepositorioClientesSQLite(conexao, carregar_cifra())
    clientes.incluir(DadosDoCliente("Antigo", "a@example.com"), datetime(2020, 1, 1))
    clientes.incluir(DadosDoCliente("Recente", "b@example.com"), datetime.now())
    conexao.close()
    admin.limpeza()
    assert "1 cadastro(s) eliminado(s)" in capsys.readouterr().out
