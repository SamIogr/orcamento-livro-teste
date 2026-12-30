"""Adaptador do banco SQLite: orçamentos, clientes e atendentes (Capítulos 16, 18 e 19).

As tabelas, as migrações e o dinheiro em centavos são os mesmos do
Capítulo 16: um banco criado pela versão 1.1.0 continua funcionando.
"""

import sqlite3
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from orcamento.adaptadores.arquivos import carregar_historico_json, guardar_copia
from orcamento.adaptadores.cifra import Cifra
from orcamento.aplicacao.portas import ClienteRegistrado, OrcamentoRegistrado, ProdutoVendido
from orcamento.dominio.clientes import DadosDoCliente
from orcamento.dominio.modelos import Item, Orcamento

NOME_BANCO = "orcamentos.db"

# Cada posição é uma versão do esquema. Para mudar o banco, acrescente um passo no fim.
MIGRACOES = [
    """
    CREATE TABLE orcamentos (
        id                   INTEGER PRIMARY KEY,
        data                 TEXT    NOT NULL,
        subtotal_centavos    INTEGER NOT NULL CHECK (subtotal_centavos >= 0),
        desconto_centavos    INTEGER NOT NULL CHECK (desconto_centavos >= 0),
        valor_final_centavos INTEGER NOT NULL CHECK (valor_final_centavos >= 0)
    );
    CREATE TABLE itens (
        id             INTEGER PRIMARY KEY,
        orcamento_id   INTEGER NOT NULL REFERENCES orcamentos (id) ON DELETE CASCADE,
        nome           TEXT    NOT NULL CHECK (length(nome) BETWEEN 1 AND 80),
        preco_centavos INTEGER NOT NULL CHECK (preco_centavos >= 0),
        quantidade     INTEGER NOT NULL CHECK (quantidade >= 1)
    );
    CREATE INDEX idx_itens_orcamento ON itens (orcamento_id);
    """,
    # Versão 2 (Capítulo 19): clientes, ligação orçamento-cliente e atendentes.
    """
    CREATE TABLE clientes (
        -- AUTOINCREMENT: o número de um cliente eliminado nunca é dado a outra pessoa.
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        nome            TEXT    NOT NULL CHECK (length(nome) BETWEEN 1 AND 80),
        contato_cifrado BLOB    NOT NULL,
        cadastrado_em   TEXT    NOT NULL,
        atualizado_em   TEXT    NOT NULL
    );
    ALTER TABLE orcamentos ADD COLUMN
        cliente_id INTEGER REFERENCES clientes (id) ON DELETE SET NULL;
    CREATE INDEX idx_orcamentos_cliente ON orcamentos (cliente_id);
    CREATE TABLE atendentes (
        usuario    TEXT PRIMARY KEY,
        hash_senha TEXT NOT NULL
    );
    """,
]


def para_centavos(valor: Decimal) -> int:
    """Decimal('68.55') -> 6855. Recusa valores com mais de duas casas."""
    centavos = valor * 100
    if centavos != centavos.to_integral_value():
        raise ValueError(f"Valor com mais de duas casas decimais: {valor}")
    return int(centavos)


def de_centavos(centavos: int) -> Decimal:
    """6855 -> Decimal('68.55'), sempre com duas casas."""
    return Decimal(centavos).scaleb(-2)


def conectar(caminho: Path) -> sqlite3.Connection:
    """Abre (ou cria) o banco e deixa o esquema na versão mais recente.

    check_same_thread=False: a API abre a conexão numa thread e pode usá-la e
    fechá-la em outra (seção 9.3). É seguro aqui porque cada requisição tem a
    sua própria conexão, usada por uma thread de cada vez.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho, check_same_thread=False)
    conexao.execute("PRAGMA foreign_keys = ON")
    atualizar_esquema(conexao)
    return conexao


def versao_do_esquema(conexao: sqlite3.Connection) -> int:
    versao: int = conexao.execute("PRAGMA user_version").fetchone()[0]
    return versao


def atualizar_esquema(conexao: sqlite3.Connection) -> None:
    atual = versao_do_esquema(conexao)
    for numero, comandos in enumerate(MIGRACOES, start=1):
        if numero > atual:
            conexao.executescript(f"BEGIN; {comandos} PRAGMA user_version = {numero}; COMMIT;")


class RepositorioSQLite:
    """Guarda e lê orçamentos no SQLite. Cumpre a porta RepositorioOrcamentos."""

    def __init__(self, conexao: sqlite3.Connection) -> None:
        self._conexao = conexao

    def salvar(self, orcamento: Orcamento, momento: datetime, cliente: int | None = None) -> int:
        with self._conexao:  # transação: grava tudo, ou nada
            cursor = self._conexao.execute(
                "INSERT INTO orcamentos (data, subtotal_centavos, desconto_centavos,"
                " valor_final_centavos, cliente_id) VALUES (?, ?, ?, ?, ?)",
                (
                    momento.isoformat(timespec="seconds"),
                    para_centavos(orcamento.subtotal),
                    para_centavos(orcamento.desconto),
                    para_centavos(orcamento.valor_final),
                    cliente,
                ),
            )
            numero = cursor.lastrowid
            assert numero is not None
            self._conexao.executemany(
                "INSERT INTO itens (orcamento_id, nome, preco_centavos, quantidade)"
                " VALUES (?, ?, ?, ?)",
                [
                    (numero, item.nome, para_centavos(item.preco), item.quantidade)
                    for item in orcamento.itens
                ],
            )
        return numero

    def _ler(self, numero: int | None, cliente: int | None = None) -> list[OrcamentoRegistrado]:
        """Lê um orçamento (pelo número), os de um cliente ou todos, com os itens."""
        linhas = self._conexao.execute(
            """
            SELECT o.id, o.data, o.subtotal_centavos, o.desconto_centavos,
                   o.valor_final_centavos, o.cliente_id, i.nome, i.preco_centavos, i.quantidade
            FROM orcamentos AS o
            JOIN itens AS i ON i.orcamento_id = o.id
            WHERE (:numero IS NULL OR o.id = :numero)
              AND (:cliente IS NULL OR o.cliente_id = :cliente)
            ORDER BY o.id, i.id
            """,
            {"numero": numero, "cliente": cliente},
        ).fetchall()
        dados: dict[int, tuple[str, int, int, int, int | None]] = {}
        itens: dict[int, list[Item]] = {}
        for oid, data, sub, desc, final, cid, nome, preco, qtd in linhas:
            dados[oid] = (data, sub, desc, final, cid)
            itens.setdefault(oid, []).append(Item(nome, de_centavos(preco), qtd))
        return [
            OrcamentoRegistrado(
                numero=oid,
                data=datetime.fromisoformat(data),
                itens=tuple(itens[oid]),
                subtotal=de_centavos(sub),
                desconto=de_centavos(desc),
                valor_final=de_centavos(final),
                cliente=cid,
            )
            for oid, (data, sub, desc, final, cid) in dados.items()
        ]

    def buscar(self, numero: int) -> OrcamentoRegistrado | None:
        encontrados = self._ler(numero)
        return encontrados[0] if encontrados else None

    def listar(self) -> list[OrcamentoRegistrado]:
        return self._ler(None)

    def mais_vendidos(self, limite: int) -> list[ProdutoVendido]:
        linhas = self._conexao.execute(
            """
            SELECT nome, SUM(quantidade), SUM(preco_centavos * quantidade)
            FROM itens
            GROUP BY nome
            ORDER BY SUM(quantidade) DESC, nome
            LIMIT ?
            """,
            (limite,),
        ).fetchall()
        return [
            ProdutoVendido(nome, unidades, de_centavos(total)) for nome, unidades, total in linhas
        ]

    def do_cliente(self, cliente: int) -> list[OrcamentoRegistrado]:
        return self._ler(None, cliente)

    def desvincular_cliente(self, cliente: int) -> int:
        with self._conexao:
            cursor = self._conexao.execute(
                "UPDATE orcamentos SET cliente_id = NULL WHERE cliente_id = ?", (cliente,)
            )
        return cursor.rowcount

    def ultimo_do_cliente(self, cliente: int) -> datetime | None:
        data = self._conexao.execute(
            "SELECT MAX(data) FROM orcamentos WHERE cliente_id = ?", (cliente,)
        ).fetchone()[0]
        return datetime.fromisoformat(data) if data else None

    def contar(self) -> int:
        total: int = self._conexao.execute("SELECT COUNT(*) FROM orcamentos").fetchone()[0]
        return total


class RepositorioClientesSQLite:
    """Guarda os clientes. O contato vai cifrado; o nome, não (seção 13.3)."""

    def __init__(self, conexao: sqlite3.Connection, cifra: Cifra) -> None:
        self._conexao = conexao
        self._cifra = cifra

    def incluir(self, dados: DadosDoCliente, momento: datetime) -> int:
        texto = momento.isoformat(timespec="seconds")
        with self._conexao:
            cursor = self._conexao.execute(
                "INSERT INTO clientes (nome, contato_cifrado, cadastrado_em, atualizado_em)"
                " VALUES (?, ?, ?, ?)",
                (dados.nome, self._cifra.cifrar(dados.contato), texto, texto),
            )
        numero = cursor.lastrowid
        assert numero is not None
        return numero

    def _registro(self, linha: tuple[int, str, bytes, str, str]) -> ClienteRegistrado:
        numero, nome, contato, cadastrado, atualizado = linha
        return ClienteRegistrado(
            numero,
            nome,
            self._cifra.decifrar(contato),
            datetime.fromisoformat(cadastrado),
            datetime.fromisoformat(atualizado),
        )

    def buscar(self, numero: int) -> ClienteRegistrado | None:
        linha = self._conexao.execute(
            "SELECT id, nome, contato_cifrado, cadastrado_em, atualizado_em"
            " FROM clientes WHERE id = ?",
            (numero,),
        ).fetchone()
        return self._registro(linha) if linha else None

    def listar(self) -> list[ClienteRegistrado]:
        linhas = self._conexao.execute(
            "SELECT id, nome, contato_cifrado, cadastrado_em, atualizado_em"
            " FROM clientes ORDER BY id"
        ).fetchall()
        return [self._registro(linha) for linha in linhas]

    def atualizar(self, numero: int, dados: DadosDoCliente, momento: datetime) -> bool:
        with self._conexao:
            cursor = self._conexao.execute(
                "UPDATE clientes SET nome = ?, contato_cifrado = ?, atualizado_em = ? WHERE id = ?",
                (
                    dados.nome,
                    self._cifra.cifrar(dados.contato),
                    momento.isoformat(timespec="seconds"),
                    numero,
                ),
            )
        return cursor.rowcount == 1

    def eliminar(self, numero: int) -> bool:
        with self._conexao:
            cursor = self._conexao.execute("DELETE FROM clientes WHERE id = ?", (numero,))
        return cursor.rowcount == 1


class RepositorioAtendentesSQLite:
    def __init__(self, conexao: sqlite3.Connection) -> None:
        self._conexao = conexao

    def incluir(self, usuario: str, hash_da_senha: str) -> None:
        with self._conexao:
            self._conexao.execute(
                "INSERT INTO atendentes (usuario, hash_senha) VALUES (?, ?)",
                (usuario, hash_da_senha),
            )

    def hash_da_senha(self, usuario: str) -> str | None:
        linha = self._conexao.execute(
            "SELECT hash_senha FROM atendentes WHERE usuario = ?", (usuario,)
        ).fetchone()
        return linha[0] if linha else None

    def trocar_hash(self, usuario: str, hash_da_senha: str) -> None:
        with self._conexao:
            self._conexao.execute(
                "UPDATE atendentes SET hash_senha = ? WHERE usuario = ?",
                (hash_da_senha, usuario),
            )


def migrar_do_json(conexao: sqlite3.Connection, caminho_json: Path) -> int:
    """Leva o histórico antigo (historico.json) para o banco, uma única vez.

    Só migra se o arquivo existir e o banco estiver vazio. No fim, o JSON é
    guardado com outro nome (nada é apagado). Devolve quantos foram migrados.
    """
    repositorio = RepositorioSQLite(conexao)
    if not caminho_json.exists() or repositorio.contar() > 0:
        return 0
    historico = carregar_historico_json(caminho_json)
    with conexao:
        for registro in historico:
            cursor = conexao.execute(
                "INSERT INTO orcamentos (data, subtotal_centavos, desconto_centavos,"
                " valor_final_centavos) VALUES (?, ?, ?, ?)",
                (
                    registro.data,
                    para_centavos(registro.subtotal),
                    para_centavos(registro.desconto),
                    para_centavos(registro.valor_final),
                ),
            )
            conexao.executemany(
                "INSERT INTO itens (orcamento_id, nome, preco_centavos, quantidade)"
                " VALUES (?, ?, ?, ?)",
                [
                    (cursor.lastrowid, item.nome, para_centavos(item.preco), item.quantidade)
                    for item in registro.itens
                ],
            )
    guardar_copia(caminho_json, "migrado")
    return len(historico)
