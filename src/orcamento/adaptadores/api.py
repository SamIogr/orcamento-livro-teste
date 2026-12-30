"""Adaptador da API web: recebe requisições HTTP e chama o ServicoDeOrcamentos.

Este arquivo só traduz: JSON para objetos do domínio na entrada, objetos do
domínio para JSON na saída. Nenhuma regra de negócio mora aqui.

Para rodar, na pasta do projeto:
    python -m uvicorn orcamento.adaptadores.api:app --reload

Em produção (Capítulo 33), sem o --reload e com a configuração nas variáveis
de ambiente: ORCAMENTO_DADOS, ORCAMENTO_LOG=json, ORCAMENTO_LIMITE_POR_MINUTO e
ORCAMENTO_TOKEN_METRICAS. Use --no-access-log: o registro de acesso do Uvicorn
grava o IP do cliente e a URL inteira; o registro em JSON daqui fica no lugar.
"""

import hmac
import logging
import os
import time
from collections.abc import Awaitable, Callable, Iterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from orcamento.adaptadores.arquivos import pasta_de_dados
from orcamento.adaptadores.cifra import ErroDeChave, carregar_cifra
from orcamento.adaptadores.producao import (
    Metricas,
    configurar_registro,
    id_do_pedido,
    limite_configurado,
)
from orcamento.adaptadores.senhas import GuardaSenhasArgon2
from orcamento.adaptadores.sessoes import DURACAO_DA_SESSAO, Sessoes
from orcamento.adaptadores.sqlite import (
    NOME_BANCO,
    RepositorioAtendentesSQLite,
    RepositorioClientesSQLite,
    RepositorioSQLite,
    conectar,
)
from orcamento.aplicacao.acesso import ServicoDeAcesso
from orcamento.aplicacao.clientes import CopiaDosDados, ServicoDeClientes
from orcamento.aplicacao.portas import ClienteRegistrado, OrcamentoRegistrado
from orcamento.aplicacao.servicos import ServicoDeOrcamentos
from orcamento.dominio.modelos import (
    ITENS_MAXIMOS,
    QUANTIDADE_MAXIMA,
    TAMANHO_MAXIMO_NOME,
    DescontoPadrao,
    Item,
    Orcamento,
)

PASTA_WEB = Path(__file__).parent / "web"
NOME_DO_COOKIE = "sessao"

# Registro de eventos (log) do programa, no mesmo terminal do Uvicorn. Com
# ORCAMENTO_LOG=json, cada evento sai numa linha de JSON (Capítulo 33).
configurar_registro()
registro = logging.getLogger("orcamento.api")
registro_de_pedidos = logging.getLogger("orcamento.pedidos")

app = FastAPI(
    title="Calculador de Orçamento",
    version="1.10.0",
    description="A API do projeto do livro *Guia Prático de Programação*.",
)

# Política de Segurança de Conteúdo (Capítulo 28, seção 16). A página só roda
# scripts e estilos servidos por ela mesma, e nenhum outro site pode embuti-la.
POLITICA_DE_CONTEUDO = (
    "default-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)
# As páginas de documentação do FastAPI carregam scripts de outro site (um CDN)
# e têm script embutido: com a política, ficavam em branco. Elas ficam de fora.
SEM_POLITICA = ("/docs", "/redoc")


@app.middleware("http")
async def politica_de_conteudo(
    pedido: Request, seguir: Callable[[Request], Awaitable[Response]]
) -> Response:
    resposta = await seguir(pedido)
    if not pedido.url.path.startswith(SEM_POLITICA):
        resposta.headers["Content-Security-Policy"] = POLITICA_DE_CONTEUDO
    return resposta


# --- Produção (Capítulo 33): identificador, registro, métricas e limite ---

metricas = Metricas()
limite = limite_configurado()
FORA_DO_LIMITE = ("/saude", "/metricas")


@app.middleware("http")
async def producao(pedido: Request, seguir: Callable[[Request], Awaitable[Response]]) -> Response:
    # Registrado por último, este middleware é o de fora: vê todos os pedidos.
    ident = id_do_pedido(pedido.headers.get("X-Request-ID"))
    inicio = time.perf_counter()
    cliente = pedido.client.host if pedido.client else "desconhecido"
    espera = 0.0
    if limite is not None and not pedido.url.path.startswith(FORA_DO_LIMITE):
        espera = limite.permitir(cliente)
    if espera > 0:
        resposta: Response = JSONResponse(
            {"detail": "Muitos pedidos. Espere um pouco e tente de novo."},
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"Retry-After": str(max(1, round(espera)))},
        )
    else:
        try:
            resposta = await seguir(pedido)
        except Exception:
            registro_de_pedidos.exception("erro", extra={"campos": {"id": ident}})
            resposta = JSONResponse(
                {"detail": "Erro interno.", "id": ident},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    ms = (time.perf_counter() - inicio) * 1000
    # O caminho da rota ("/api/v1/orcamentos/{numero}"), e não o pedido
    # ("/api/v1/orcamentos/7"): assim as métricas não crescem sem fim.
    # O pedido recusado pelo limite nem chega a escolher a rota.
    rota_encontrada = pedido.scope.get("route")
    rota = getattr(rota_encontrada, "path", None) or ("(limite)" if espera > 0 else "(outra)")
    metricas.registrar(pedido.method, rota, resposta.status_code, ms)
    registro_de_pedidos.info(
        "pedido",
        extra={
            "campos": {
                "id": ident,
                "metodo": pedido.method,
                "rota": rota,
                "situacao": resposta.status_code,
                "ms": round(ms, 1),
            }
        },
    )
    resposta.headers["X-Request-ID"] = ident
    return resposta


# --- Formatos de entrada e de saída (o "contrato" da API) ---


class ItemEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    nome: str = Field(min_length=1, max_length=TAMANHO_MAXIMO_NOME)
    preco: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    quantidade: int = Field(ge=1, le=QUANTIDADE_MAXIMA)


class PedidoDeOrcamento(BaseModel):
    itens: list[ItemEntrada] = Field(min_length=1, max_length=ITENS_MAXIMOS)

    def para_dominio(self) -> Orcamento:
        orcamento = Orcamento()
        for item in self.itens:
            orcamento.adicionar(Item(item.nome, item.preco, item.quantidade))
        return orcamento


class ResultadoDoCalculo(BaseModel):
    unidades: int
    subtotal: Decimal
    desconto: Decimal
    valor_final: Decimal


class ItemSaida(BaseModel):
    nome: str
    preco: Decimal
    quantidade: int


class ResumoSaida(BaseModel):
    numero: int
    data: datetime
    produtos: int
    valor_final: Decimal


class OrcamentoSaida(BaseModel):
    numero: int
    data: datetime
    itens: list[ItemSaida]
    unidades: int
    subtotal: Decimal
    desconto: Decimal
    valor_final: Decimal

    @classmethod
    def de(cls, registro: OrcamentoRegistrado) -> "OrcamentoSaida":
        return cls(
            numero=registro.numero,
            data=registro.data,
            itens=[
                ItemSaida(nome=i.nome, preco=i.preco, quantidade=i.quantidade)
                for i in registro.itens
            ],
            unidades=registro.unidades,
            subtotal=registro.subtotal,
            desconto=registro.desconto,
            valor_final=registro.valor_final,
        )


class ProdutoSaida(BaseModel):
    nome: str
    unidades: int
    total: Decimal


# --- Dependência: um serviço, com a sua conexão, para cada requisição ---


def obter_servico() -> Iterator[ServicoDeOrcamentos]:
    conexao = conectar(pasta_de_dados() / NOME_BANCO)
    try:
        yield ServicoDeOrcamentos(RepositorioSQLite(conexao))
    finally:
        conexao.close()


Servico = Annotated[ServicoDeOrcamentos, Depends(obter_servico)]


# --- Rotas ---


# --- Saúde e métricas (Capítulo 33) ---


@app.get("/saude")
def saude() -> JSONResponse:
    """Responde 200 se a API e o banco estão de pé; 503 se o banco falhou."""
    try:
        conexao = conectar(pasta_de_dados() / NOME_BANCO)
        try:
            conexao.execute("SELECT 1").fetchone()
        finally:
            conexao.close()
    except Exception:
        registro.exception("Verificação de saúde: o banco não respondeu.")
        return JSONResponse({"situacao": "falha"}, status_code=503)
    return JSONResponse({"situacao": "ok", "versao": app.version})


@app.get("/metricas", response_class=PlainTextResponse)
def ver_metricas(authorization: Annotated[str | None, Header()] = None) -> str:
    """As métricas, só para quem tem o token de ORCAMENTO_TOKEN_METRICAS."""
    token = os.environ.get("ORCAMENTO_TOKEN_METRICAS", "")
    recebido = (authorization or "").removeprefix("Bearer ")
    # Sem token configurado, a rota nem aparece. compare_digest evita que o
    # tempo da comparação revele quantas letras do token estavam certas.
    if not token or not hmac.compare_digest(recebido.encode(), token.encode()):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return metricas.texto()


@app.get("/api/v1/desconto")
def desconto(subtotal: Annotated[Decimal, Query(ge=0)]) -> dict[str, Decimal]:
    return {"subtotal": subtotal, "desconto": DescontoPadrao().calcular(subtotal)}


@app.post("/api/v1/orcamentos/calculo")
def calcular(pedido: PedidoDeOrcamento) -> ResultadoDoCalculo:
    orcamento = pedido.para_dominio()
    return ResultadoDoCalculo(
        unidades=orcamento.unidades,
        subtotal=orcamento.subtotal,
        desconto=orcamento.desconto,
        valor_final=orcamento.valor_final,
    )


@app.post("/api/v1/orcamentos", status_code=status.HTTP_201_CREATED)
def criar_orcamento(
    pedido: PedidoDeOrcamento, servico: Servico, resposta: Response
) -> OrcamentoSaida:
    registro = servico.registrar(pedido.para_dominio())  # o servidor refaz todas as contas
    resposta.headers["Location"] = f"/api/v1/orcamentos/{registro.numero}"
    return OrcamentoSaida.de(registro)


@app.get("/api/v1/orcamentos")
def listar(servico: Servico) -> list[ResumoSaida]:
    return [
        ResumoSaida(numero=r.numero, data=r.data, produtos=len(r.itens), valor_final=r.valor_final)
        for r in servico.listar()
    ]


@app.get("/api/v1/orcamentos/{numero}")
def buscar(numero: int, servico: Servico) -> OrcamentoSaida:
    registro = servico.buscar(numero)
    if registro is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Orçamento nº {numero} não encontrado.")
    return OrcamentoSaida.de(registro)


@app.get("/api/v1/produtos/mais-vendidos")
def mais_vendidos(
    servico: Servico, limite: Annotated[int, Query(ge=1, le=50)] = 5
) -> list[ProdutoSaida]:
    return [
        ProdutoSaida(nome=p.nome, unidades=p.unidades, total=p.total)
        for p in servico.mais_vendidos(limite)
    ]


# --- Capítulo 19: atendentes, sessões e o cadastro de clientes ---

GUARDA_SENHAS = GuardaSenhasArgon2()
SESSOES = Sessoes()

# O que a loja informa ao titular sobre o tratamento (art. 9º da LGPD).
TRATAMENTO = {
    "controlador": "Loja do exemplo do livro",
    "finalidade": "Preparar e enviar orçamentos pedidos pelo próprio cliente.",
    "base_legal": "LGPD, art. 7º, V: procedimentos preliminares de contrato, a pedido do titular.",
    "dados": "nome e um contato (e-mail ou telefone)",
    "prazo_de_guarda": "Dois anos depois do último orçamento ou da última atualização.",
    "compartilhamento": "Nenhum.",
}


class Credenciais(BaseModel):
    usuario: str = Field(max_length=30)
    senha: str = Field(max_length=128)


class ClienteEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")  # campo que não foi pedido é recusado

    nome: str = Field(max_length=80)
    contato: str = Field(max_length=254)


class ClienteSaida(BaseModel):
    numero: int
    nome: str
    contato: str
    cadastrado_em: datetime
    atualizado_em: datetime

    @classmethod
    def de(cls, cliente: ClienteRegistrado) -> "ClienteSaida":
        return cls(
            numero=cliente.numero,
            nome=cliente.nome,
            contato=cliente.contato,
            cadastrado_em=cliente.cadastrado_em,
            atualizado_em=cliente.atualizado_em,
        )


class ClienteResumo(BaseModel):
    numero: int
    nome: str


class CopiaSaida(BaseModel):
    gerada_em: datetime
    tratamento: dict[str, str]
    cliente: ClienteSaida
    orcamentos: list[OrcamentoSaida]

    @classmethod
    def de(cls, copia: CopiaDosDados) -> "CopiaSaida":
        return cls(
            gerada_em=copia.gerada_em,
            tratamento=TRATAMENTO,
            cliente=ClienteSaida.de(copia.cliente),
            orcamentos=[OrcamentoSaida.de(o) for o in copia.orcamentos],
        )


def obter_acesso() -> Iterator[ServicoDeAcesso]:
    conexao = conectar(pasta_de_dados() / NOME_BANCO)
    try:
        yield ServicoDeAcesso(RepositorioAtendentesSQLite(conexao), GUARDA_SENHAS)
    finally:
        conexao.close()


def obter_servico_de_clientes() -> Iterator[ServicoDeClientes]:
    cifra = carregar_cifra()  # sem a chave, nem abre o banco (veja o tratador abaixo)
    conexao = conectar(pasta_de_dados() / NOME_BANCO)
    try:
        yield ServicoDeClientes(
            RepositorioClientesSQLite(conexao, cifra), RepositorioSQLite(conexao)
        )
    finally:
        conexao.close()


def atendente_logado(
    sessao: Annotated[str | None, Cookie(alias=NOME_DO_COOKIE)] = None,
) -> str:
    """Controle de acesso: só passa quem tem uma sessão aberta."""
    usuario = SESSOES.usuario(sessao) if sessao else None
    if usuario is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Entre com usuário e senha.")
    return usuario


def sem_cache(resposta: Response) -> None:
    """Dados pessoais não devem ficar guardados no cache do navegador."""
    resposta.headers["Cache-Control"] = "no-store"


Clientes = Annotated[ServicoDeClientes, Depends(obter_servico_de_clientes)]
Atendente = Annotated[str, Depends(atendente_logado)]


@app.exception_handler(ErroDeChave)
def chave_com_problema(_: Request, erro: ErroDeChave) -> JSONResponse:
    registro.error("Cadastro de clientes indisponível: %s", erro)
    return JSONResponse(
        {"detail": "O cadastro de clientes está indisponível."},
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


@app.post("/api/v1/sessao", status_code=status.HTTP_204_NO_CONTENT)
def entrar(
    credenciais: Credenciais,
    acesso: Annotated[ServicoDeAcesso, Depends(obter_acesso)],
    resposta: Response,
) -> None:
    usuario = acesso.entrar(credenciais.usuario, credenciais.senha)
    if usuario is None:
        registro.warning("Entrada recusada.")  # sem o usuário digitado e sem a senha
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuário ou senha incorretos.")
    resposta.set_cookie(
        NOME_DO_COOKIE,
        SESSOES.abrir(usuario),
        max_age=int(DURACAO_DA_SESSAO.total_seconds()),
        httponly=True,  # o JavaScript da página não lê o cookie
        secure=True,  # só viaja por HTTPS (e por http://localhost, no navegador)
        samesite="strict",  # não vai junto em requisições que começam em outro site
    )
    registro.info("Atendente %s entrou.", usuario)


@app.get("/api/v1/sessao")
def quem_sou(usuario: Atendente) -> dict[str, str]:
    return {"usuario": usuario}


@app.delete("/api/v1/sessao", status_code=status.HTTP_204_NO_CONTENT)
def sair(
    resposta: Response,
    sessao: Annotated[str | None, Cookie(alias=NOME_DO_COOKIE)] = None,
) -> None:
    if sessao:
        SESSOES.fechar(sessao)
    resposta.delete_cookie(NOME_DO_COOKIE, httponly=True, secure=True, samesite="strict")


rotas_de_clientes = APIRouter(
    prefix="/api/v1/clientes", dependencies=[Depends(atendente_logado), Depends(sem_cache)]
)


def _nao_encontrado(numero: int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"Cliente nº {numero} não encontrado.")


def _dados_invalidos(erro: ValueError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro))


@rotas_de_clientes.post("", status_code=status.HTTP_201_CREATED)
def cadastrar_cliente(
    entrada: ClienteEntrada, servico: Clientes, atendente: Atendente, resposta: Response
) -> ClienteSaida:
    try:
        cliente = servico.cadastrar(entrada.nome, entrada.contato)
    except ValueError as erro:
        raise _dados_invalidos(erro) from erro
    resposta.headers["Location"] = f"/api/v1/clientes/{cliente.numero}"
    registro.info("Cliente nº %d cadastrado por %s.", cliente.numero, atendente)
    return ClienteSaida.de(cliente)


@rotas_de_clientes.get("")
def listar_clientes(servico: Clientes) -> list[ClienteResumo]:
    return [ClienteResumo(numero=c.numero, nome=c.nome) for c in servico.listar()]


@rotas_de_clientes.get("/{numero}")
def buscar_cliente(numero: int, servico: Clientes) -> ClienteSaida:
    cliente = servico.buscar(numero)
    if cliente is None:
        raise _nao_encontrado(numero)
    return ClienteSaida.de(cliente)


@rotas_de_clientes.put("/{numero}")
def corrigir_cliente(
    numero: int, entrada: ClienteEntrada, servico: Clientes, atendente: Atendente
) -> ClienteSaida:
    try:
        cliente = servico.corrigir(numero, entrada.nome, entrada.contato)
    except ValueError as erro:
        raise _dados_invalidos(erro) from erro
    if cliente is None:
        raise _nao_encontrado(numero)
    registro.info("Cliente nº %d corrigido por %s.", numero, atendente)
    return ClienteSaida.de(cliente)


@rotas_de_clientes.get("/{numero}/copia")
def copia_dos_dados(
    numero: int, servico: Clientes, atendente: Atendente, resposta: Response
) -> CopiaSaida:
    copia = servico.copia(numero)
    if copia is None:
        raise _nao_encontrado(numero)
    resposta.headers["Content-Disposition"] = f'attachment; filename="cliente-{numero}.json"'
    registro.info("Cópia dos dados do cliente nº %d gerada por %s.", numero, atendente)
    return CopiaSaida.de(copia)


@rotas_de_clientes.delete("/{numero}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_cliente(numero: int, servico: Clientes, atendente: Atendente) -> None:
    if not servico.eliminar(numero):
        raise _nao_encontrado(numero)
    registro.info("Cliente nº %d eliminado por %s.", numero, atendente)


@rotas_de_clientes.post("/{numero}/orcamentos", status_code=status.HTTP_201_CREATED)
def orcamento_do_cliente(
    numero: int, pedido: PedidoDeOrcamento, servico: Servico, clientes: Clientes
) -> OrcamentoSaida:
    if clientes.buscar(numero) is None:
        raise _nao_encontrado(numero)
    return OrcamentoSaida.de(servico.registrar(pedido.para_dominio(), cliente=numero))


app.include_router(rotas_de_clientes)


# A página web (Capítulo 17), servida pela própria API. Fica por último: as
# rotas acima têm prioridade, e todo o resto vira um pedido de arquivo.
app.mount("/", StaticFiles(directory=PASTA_WEB, html=True), name="web")
