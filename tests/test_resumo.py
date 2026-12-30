"""O resumo em linguagem natural: a resposta do modelo é conferida (Capítulo 27).

Nenhum teste chama um modelo de verdade. O redator falso e o cliente falso
devolvem respostas escritas à mão, certas e erradas, para ver o que o
programa faz com cada uma.
"""

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from orcamento.aplicacao.resumo import ServicoDeResumo
from orcamento.dominio.modelos import Item, Orcamento
from orcamento.dominio.resumo import ler_reais, problemas_do_resumo, valores_citados


def orcamento() -> Orcamento:
    o = Orcamento()
    o.adicionar(Item("Monitor 24 pol.", Decimal("899.00"), 1))
    o.adicionar(Item("Cabo HDMI", Decimal("29.90"), 2))
    return o  # subtotal 958,80; desconto 95,88; final 862,92


class RedatorFalso:
    def __init__(self, texto: str | None) -> None:
        self.texto = texto

    def escrever(self, orcamento: Orcamento) -> str | None:
        return self.texto


def test_valores_citados_e_lidos() -> None:
    assert valores_citados("Total R$ 862,92 e desconto de R$95,88.") == ["862,92", "95,88"]
    assert ler_reais("1.234,50") == Decimal("1234.50")
    assert ler_reais("862") == Decimal("862.00")
    assert ler_reais("12.34") is None  # ponto como decimal: não é o formato do recibo
    assert ler_reais("") is None


def test_resumo_certo_passa() -> None:
    texto = "Um monitor e dois cabos HDMI, por R$ 862,92 já com R$ 95,88 de desconto."
    assert ServicoDeResumo(RedatorFalso(texto)).resumir(orcamento()).texto == texto


@pytest.mark.parametrize(
    ("texto", "problema"),
    [
        ("Tudo por R$ 850,00 à vista.", "valor que não está no orçamento: R$ 850,00"),
        ("Veja em https://exemplo.com.br", "resumo com link"),
        ("   ", "resumo vazio"),
        ("a" * 301, "resumo com mais de 300 caracteres"),
    ],
)
def test_resumo_errado_e_descartado(texto: str, problema: str) -> None:
    resultado = ServicoDeResumo(RedatorFalso(texto)).resumir(orcamento())
    assert resultado.texto is None
    assert problema in resultado.problemas


def test_sem_resposta_do_redator() -> None:
    resultado = ServicoDeResumo(RedatorFalso(None)).resumir(orcamento())
    assert resultado.texto is None


def test_problemas_do_resumo_lista_cada_valor_inventado() -> None:
    problemas = problemas_do_resumo("De R$ 900,00 por R$ 862,92 e frete de R$ 15,00.", orcamento())
    assert problemas == [
        "valor que não está no orçamento: R$ 900,00",
        "valor que não está no orçamento: R$ 15,00",
    ]


# --- O adaptador do Claude, com um cliente falso no lugar do pacote anthropic ---
anthropic = pytest.importorskip("anthropic")
from orcamento.adaptadores.redator_claude import RedatorClaude, dados_do_orcamento  # noqa: E402


class ClienteFalso:
    def __init__(self, resposta: object) -> None:
        self.pedidos: list[dict] = []
        self.messages = SimpleNamespace(create=self._create)
        self._resposta = resposta

    def _create(self, **pedido: object) -> object:
        self.pedidos.append(pedido)
        if isinstance(self._resposta, Exception):
            raise self._resposta
        return self._resposta


def resposta(texto: str, parada: str = "end_turn") -> SimpleNamespace:
    return SimpleNamespace(stop_reason=parada, content=[SimpleNamespace(type="text", text=texto)])


def test_dados_enviados_nao_tem_cliente_e_usam_reais() -> None:
    dados = json.loads(dados_do_orcamento(orcamento()))
    assert dados["valor_final"] == "R$ 862,92"
    assert set(dados) == {"itens", "subtotal", "desconto", "valor_final"}


def test_redator_le_o_json_da_resposta() -> None:
    cliente = ClienteFalso(resposta(json.dumps({"resumo": "Fica em R$ 862,92."})))
    assert RedatorClaude(cliente).escrever(orcamento()) == "Fica em R$ 862,92."  # type: ignore[arg-type]
    pedido = cliente.pedidos[0]
    assert "temperature" not in pedido
    assert pedido["output_config"]["format"]["type"] == "json_schema"


@pytest.mark.parametrize(
    "resposta_do_modelo",
    [
        resposta("não é JSON"),
        resposta(json.dumps({"outro_campo": 1})),
        resposta(json.dumps({"resumo": "cortado"}), parada="max_tokens"),
        resposta("", parada="refusal"),
    ],
)
def test_redator_devolve_none_quando_a_resposta_nao_serve(resposta_do_modelo: object) -> None:
    assert RedatorClaude(ClienteFalso(resposta_do_modelo)).escrever(orcamento()) is None  # type: ignore[arg-type]


def test_redator_sem_rede_devolve_none() -> None:
    erro = anthropic.APIConnectionError(request=None)  # type: ignore[arg-type]
    assert RedatorClaude(ClienteFalso(erro)).escrever(orcamento()) is None  # type: ignore[arg-type]
