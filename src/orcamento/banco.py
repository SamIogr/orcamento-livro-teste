"""Guarda os orçamentos num banco de dados SQLite (Capítulo 16).

O banco é um único arquivo (orcamentos.db) na pasta de dados. Ele tem duas
tabelas ligadas entre si: `orcamentos` (uma linha por orçamento) e `itens`
(uma linha por produto de cada orçamento).

Dinheiro é guardado em CENTAVOS, como número inteiro (Capítulo 3): o SQLite
não tem um tipo decimal exato.

Este módulo não conversa com o usuário: problemas viram exceções, e a
interface decide o que mostrar.
"""

import sqlite3
from decimal import Decimal
from pathlib import Path

from orcamento.armazenamento import RegistroGravado, carregar_historico, guardar_copia
from orcamento.validacao import ItemSalvo, RegistroSalvo

NOME_BANCO = "orcamentos.db"

# Cada posição da lista é uma versão do esquema. Para mudar o banco no futuro,
# acrescente um novo passo no fim da lista: nunca altere um passo que já existe.
MIGRACOES = [
    # Versão 1: as duas tabelas e o índice que acelera a busca dos itens.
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
    """Abre (ou cria) o banco e deixa o esquema na versão mais recente."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho)
    conexao.execute("PRAGMA foreign_keys = ON")
    atualizar_esquema(conexao)
    return conexao


def versao_do_esquema(conexao: sqlite3.Connection) -> int:
    versao: int = conexao.execute("PRAGMA user_version").fetchone()[0]
    return versao


def atualizar_esquema(conexao: sqlite3.Connection) -> None:
    """Aplica, em ordem, as migrações que o banco ainda não tem."""
    atual = versao_do_esquema(conexao)
    for numero, comandos in enumerate(MIGRACOES, start=1):
        if numero > atual:
            conexao.executescript(f"BEGIN; {comandos} PRAGMA user_version = {numero}; COMMIT;")


def salvar_orcamento(conexao: sqlite3.Connection, registro: RegistroGravado) -> int:
    """Grava um orçamento e os seus itens numa única transação. Devolve o id."""
    with conexao:  # transação: grava tudo, ou nada (se algo falhar no meio)
        cursor = conexao.execute(
            "INSERT INTO orcamentos (data, subtotal_centavos, desconto_centavos,"
            " valor_final_centavos) VALUES (?, ?, ?, ?)",
            (
                registro["data"],
                para_centavos(Decimal(registro["subtotal"])),
                para_centavos(Decimal(registro["desconto"])),
                para_centavos(Decimal(registro["valor_final"])),
            ),
        )
        orcamento_id = cursor.lastrowid
        assert orcamento_id is not None
        conexao.executemany(
            "INSERT INTO itens (orcamento_id, nome, preco_centavos, quantidade)"
            " VALUES (?, ?, ?, ?)",
            [
                (
                    orcamento_id,
                    item["nome"],
                    para_centavos(Decimal(item["preco"])),
                    item["quantidade"],
                )
                for item in registro["itens"]
            ],
        )
    return orcamento_id


def listar_orcamentos(conexao: sqlite3.Connection) -> list[RegistroSalvo]:
    """Lê todos os orçamentos, com os itens, numa única consulta com JOIN."""
    linhas = conexao.execute(
        """
        SELECT o.id, o.data, o.subtotal_centavos, o.desconto_centavos,
               o.valor_final_centavos, i.nome, i.preco_centavos, i.quantidade
        FROM orcamentos AS o
        JOIN itens AS i ON i.orcamento_id = o.id
        ORDER BY o.data, o.id, i.id
        """
    ).fetchall()

    registros: dict[int, RegistroSalvo] = {}
    for oid, data, sub, desc, final, nome, preco, qtd in linhas:
        item = ItemSalvo(nome=nome, preco=de_centavos(preco), quantidade=qtd)
        if oid not in registros:
            registros[oid] = RegistroSalvo(
                data=data,
                itens=[item],
                subtotal=de_centavos(sub),
                desconto=de_centavos(desc),
                valor_final=de_centavos(final),
            )
        else:
            registros[oid].itens.append(item)
    return list(registros.values())


def produtos_mais_vendidos(
    conexao: sqlite3.Connection, limite: int = 5
) -> list[tuple[str, int, Decimal]]:
    """Os produtos com mais unidades vendidas: (nome, unidades, total em reais)."""
    linhas = conexao.execute(
        """
        SELECT nome, SUM(quantidade) AS unidades,
               SUM(preco_centavos * quantidade) AS total_centavos
        FROM itens
        GROUP BY nome
        ORDER BY unidades DESC, nome
        LIMIT ?
        """,
        (limite,),
    ).fetchall()
    return [(nome, unidades, de_centavos(total)) for nome, unidades, total in linhas]


def contar_orcamentos(conexao: sqlite3.Connection) -> int:
    total: int = conexao.execute("SELECT COUNT(*) FROM orcamentos").fetchone()[0]
    return total


def migrar_do_json(conexao: sqlite3.Connection, caminho_json: Path) -> int:
    """Leva o histórico antigo (historico.json) para o banco, uma única vez.

    Só migra se o arquivo existir e o banco ainda estiver vazio. Tudo é gravado
    numa só transação; no fim, o arquivo JSON é guardado com outro nome
    (nada é apagado). Devolve quantos orçamentos foram migrados.
    """
    if not caminho_json.exists() or contar_orcamentos(conexao) > 0:
        return 0
    historico = carregar_historico(caminho_json)  # já validado pela Pydantic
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
