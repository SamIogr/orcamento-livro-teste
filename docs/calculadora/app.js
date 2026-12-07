// Liga a página às regras de negócio: lê o formulário, atualiza a tabela e o resumo.
// Este é o "interface_cli.py" da versão web: só ele mexe na página (o DOM).
import {
  calcularDesconto,
  calcularSubtotal,
  contarUnidades,
  converterPreco,
  converterQuantidade,
  formatarReais,
} from "./calculos.js";

const TAMANHO_MAXIMO_NOME = 40;
const ITENS_MAXIMOS = 50;

const itens = [];

const formulario = document.querySelector("#form-item");
const campoNome = document.querySelector("#nome");
const campoPreco = document.querySelector("#preco");
const campoQuantidade = document.querySelector("#quantidade");
const corpoTabela = document.querySelector("#corpo-tabela");
const avisoVazio = document.querySelector("#vazio");

// Mostra (ou apaga) a mensagem de erro de um campo.
function mostrarErro(campo, mensagem) {
  const paragrafo = document.querySelector(`#erro-${campo.id}`);
  paragrafo.textContent = mensagem;
  campo.setAttribute("aria-invalid", mensagem ? "true" : "false");
}

// Tenta uma conversão; se der erro, mostra a mensagem ao lado do campo.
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

// Redesenha a tabela e o resumo a partir da lista de itens.
function atualizarTela() {
  corpoTabela.replaceChildren();
  for (const item of itens) {
    const linha = document.createElement("tr");
    for (const texto of [
      item.nome,
      String(item.quantidade),
      formatarReais(item.precoCentavos),
      formatarReais(item.precoCentavos * item.quantidade),
    ]) {
      const celula = document.createElement("td");
      celula.textContent = texto; // textContent: o texto nunca vira HTML (caixa 🔒)
      linha.append(celula);
    }
    corpoTabela.append(linha);
  }
  avisoVazio.hidden = itens.length > 0;

  const subtotal = calcularSubtotal(itens);
  const desconto = calcularDesconto(subtotal);
  document.querySelector("#unidades").textContent = String(contarUnidades(itens));
  document.querySelector("#subtotal").textContent = formatarReais(subtotal);
  document.querySelector("#desconto").textContent = formatarReais(desconto);
  document.querySelector("#valor-final").textContent = formatarReais(subtotal - desconto);
}

formulario.addEventListener("submit", (evento) => {
  evento.preventDefault(); // não recarrega a página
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
  atualizarTela();
  formulario.reset();
  campoNome.focus();
});

document.querySelector("#limpar").addEventListener("click", () => {
  itens.length = 0;
  atualizarTela();
  campoNome.focus();
});

atualizarTela();
