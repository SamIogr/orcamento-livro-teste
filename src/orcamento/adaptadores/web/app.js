// Liga a página à API: lê o formulário, pede os totais ao servidor e mostra o histórico.
// Este é o "terminal.py" da versão web: só ele mexe na página (o DOM).
import { buscarHistorico, calcularNoServidor, salvarOrcamento } from "./api.js";
import { converterPreco, converterQuantidade, formatarReais } from "./formatos.js";

const TAMANHO_MAXIMO_NOME = 40;
const ITENS_MAXIMOS = 50;

const itens = [];
let ultimoPedido = 0; // número do pedido de cálculo mais recente (seção 7.3)

const formulario = document.querySelector("#form-item");
const campoNome = document.querySelector("#nome");
const campoPreco = document.querySelector("#preco");
const campoQuantidade = document.querySelector("#quantidade");
const corpoTabela = document.querySelector("#corpo-tabela");
const avisoVazio = document.querySelector("#vazio");
const situacao = document.querySelector("#situacao");
const corpoHistorico = document.querySelector("#corpo-historico");
const historicoVazio = document.querySelector("#historico-vazio");

function mostrarErro(campo, mensagem) {
  const paragrafo = document.querySelector(`#erro-${campo.id}`);
  paragrafo.textContent = mensagem;
  campo.setAttribute("aria-invalid", mensagem ? "true" : "false");
}

function lerCampo(campo, converter) {
  try {
    const valor = converter(campo.value);
    mostrarErro(campo, "");
    return valor;
  } catch (erro) {
    mostrarErro(campo, erro.message);
    return null;
  }
}

function lerNome() {
  const nome = campoNome.value.trim();
  if (nome === "" || nome.length > TAMANHO_MAXIMO_NOME) {
    mostrarErro(campoNome, `Digite o nome do produto (até ${TAMANHO_MAXIMO_NOME} caracteres).`);
    return null;
  }
  mostrarErro(campoNome, "");
  return nome;
}

// Cria uma linha de tabela com um texto em cada célula (textContent: nunca vira HTML).
function criarLinha(textos) {
  const linha = document.createElement("tr");
  for (const texto of textos) {
    const celula = document.createElement("td");
    celula.textContent = texto;
    linha.append(celula);
  }
  return linha;
}

// Mostra os totais; "valores" vem da API, com o dinheiro em texto ("185.08").
function mostrarResumo(valores) {
  document.querySelector("#unidades").textContent = String(valores.unidades);
  for (const [id, chave] of [
    ["#subtotal", "subtotal"],
    ["#desconto", "desconto"],
    ["#valor-final", "valor_final"],
  ]) {
    document.querySelector(id).textContent = formatarReais(converterPreco(valores[chave]));
  }
}

// Redesenha a tabela e pede ao servidor os totais da lista atual.
async function atualizarTela() {
  corpoTabela.replaceChildren(
    ...itens.map((item) =>
      criarLinha([
        item.nome,
        String(item.quantidade),
        formatarReais(item.precoCentavos),
        formatarReais(item.precoCentavos * item.quantidade),
      ]),
    ),
  );
  avisoVazio.hidden = itens.length > 0;

  const pedido = ++ultimoPedido;
  if (itens.length === 0) {
    mostrarResumo({ unidades: 0, subtotal: "0", desconto: "0", valor_final: "0" });
    return;
  }
  try {
    const valores = await calcularNoServidor(itens);
    if (pedido === ultimoPedido) {
      mostrarResumo(valores); // só a resposta do pedido mais recente vai para a tela
    }
  } catch (erro) {
    if (pedido === ultimoPedido) {
      for (const id of ["#unidades", "#subtotal", "#desconto", "#valor-final"]) {
        document.querySelector(id).textContent = "—"; // nunca mostrar um total errado
      }
      // TypeError: nem chegou ao servidor. Outro erro: a API respondeu, mas mal (Capítulo 29).
      situacao.textContent =
        erro instanceof TypeError
          ? "Não foi possível calcular os totais. A API está rodando?"
          : `Não foi possível calcular os totais. ${erro.message}`;
    }
  }
}

formulario.addEventListener("submit", (evento) => {
  evento.preventDefault();
  const nome = lerNome();
  const precoCentavos = lerCampo(campoPreco, converterPreco);
  const quantidade = lerCampo(campoQuantidade, converterQuantidade);
  if (nome === null || precoCentavos === null || quantidade === null) {
    return;
  }
  if (itens.length >= ITENS_MAXIMOS) {
    mostrarErro(campoNome, `O orçamento já tem ${ITENS_MAXIMOS} produtos.`);
    return;
  }
  itens.push({ nome, precoCentavos, quantidade });
  situacao.textContent = "";
  atualizarTela();
  formulario.reset();
  campoNome.focus();
});

document.querySelector("#limpar").addEventListener("click", () => {
  itens.length = 0;
  situacao.textContent = "";
  atualizarTela();
  campoNome.focus();
});

// "2026-12-07T10:30:00" -> "07/12/2026 10:30"
function formatarData(texto) {
  const [data, hora] = texto.split("T");
  const [ano, mes, dia] = data.split("-");
  return `${dia}/${mes}/${ano} ${hora.slice(0, 5)}`;
}

async function atualizarHistorico() {
  try {
    const resumos = await buscarHistorico();
    corpoHistorico.replaceChildren(
      ...resumos.map((resumo) =>
        criarLinha([
          String(resumo.numero),
          formatarData(resumo.data),
          String(resumo.produtos),
          formatarReais(converterPreco(resumo.valor_final)),
        ]),
      ),
    );
    historicoVazio.hidden = resumos.length > 0;
  } catch (erro) {
    historicoVazio.hidden = false;
    historicoVazio.textContent = "Não foi possível carregar o histórico. A API está rodando?";
  }
}

document.querySelector("#salvar").addEventListener("click", async () => {
  if (itens.length === 0) {
    situacao.textContent = "Adicione pelo menos um produto antes de salvar.";
    return;
  }
  situacao.textContent = "Salvando…";
  try {
    const salvo = await salvarOrcamento(itens);
    situacao.textContent = `Orçamento nº ${salvo.numero} salvo.`;
    itens.length = 0;
    atualizarTela();
    await atualizarHistorico();
  } catch (erro) {
    // TypeError: a requisição nem chegou ao servidor (rede fora, API desligada).
    situacao.textContent =
      erro instanceof TypeError ? "Não foi possível falar com a API. Ela está rodando?" : erro.message;
  }
});

atualizarTela();
atualizarHistorico();
