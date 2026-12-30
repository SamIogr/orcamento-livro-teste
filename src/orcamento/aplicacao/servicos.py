"""Os casos de uso do Calculador de Orçamento (Capítulo 18).

Cada método é uma coisa que alguém faz com o sistema: registrar um
orçamento, consultar o histórico, ver os produtos mais vendidos. O terminal
e a API chamam estes mesmos métodos; nenhum dos dois repete as regras.
"""

from collections.abc import Callable
from datetime import datetime

from orcamento.aplicacao.portas import OrcamentoRegistrado, ProdutoVendido, RepositorioOrcamentos
from orcamento.dominio.modelos import Orcamento
from orcamento.dominio.precos import PrecoSuspeito, ReferenciaDePrecos


class ServicoDeOrcamentos:
    def __init__(
        self,
        repositorio: RepositorioOrcamentos,
        relogio: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._repositorio = repositorio
        self._relogio = relogio  # nos testes, um relógio parado deixa a data previsível

    def registrar(self, orcamento: Orcamento, cliente: int | None = None) -> OrcamentoRegistrado:
        """Guarda o orçamento e devolve o registro, já com número e data."""
        if not orcamento.itens:
            raise ValueError("O orçamento precisa ter pelo menos um produto.")
        momento = self._relogio().replace(microsecond=0)
        numero = self._repositorio.salvar(orcamento, momento, cliente)
        return OrcamentoRegistrado(
            numero=numero,
            data=momento,
            itens=orcamento.itens,
            subtotal=orcamento.subtotal,
            desconto=orcamento.desconto,
            valor_final=orcamento.valor_final,
            cliente=cliente,
        )

    def buscar(self, numero: int) -> OrcamentoRegistrado | None:
        return self._repositorio.buscar(numero)

    def listar(self) -> list[OrcamentoRegistrado]:
        return self._repositorio.listar()

    def mais_vendidos(self, limite: int = 5) -> list[ProdutoVendido]:
        return self._repositorio.mais_vendidos(limite)

    def conferir_precos(self, orcamento: Orcamento) -> list[PrecoSuspeito]:
        """Compara cada preço com o de costume, aprendido no histórico (Capítulo 26)."""
        historico = (item for registro in self._repositorio.listar() for item in registro.itens)
        referencia = ReferenciaDePrecos.aprender(historico)
        avisos = (referencia.conferir(item) for item in orcamento.itens)
        return [aviso for aviso in avisos if aviso is not None]
