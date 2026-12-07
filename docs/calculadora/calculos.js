// Regras de negócio do Calculador de Orçamento, em JavaScript (Capítulo 17).
// As mesmas regras do calculos.py: este módulo não mexe na página.
// Dinheiro em CENTAVOS inteiros: o JavaScript não tem um tipo decimal exato.

export const LIMITE_DESCONTO_CENTAVOS = 20000; // R$ 200,00
export const QUANTIDADE_MAXIMA = 10000;

// "75,50" ou "75.50" -> 7550. Lança um Error com mensagem clara se for inválido.
export function converterPreco(texto) {
  const limpo = texto.trim().replace(",", ".");
  const [inteira, centavos = "", ...sobra] = limpo.split(".");
  const soDigitos = /^[0-9]+$/;
  const valido =
    sobra.length === 0 &&
    soDigitos.test(inteira) &&
    (centavos === "" || (soDigitos.test(centavos) && centavos.length <= 2));
  if (!valido) {
    throw new Error("Preço inválido. Use só números, com vírgula ou ponto e até 2 casas.");
  }
  return Number(inteira) * 100 + Number(centavos.padEnd(2, "0"));
}

// "3" -> 3. Lança um Error se não for um inteiro de 1 a QUANTIDADE_MAXIMA.
export function converterQuantidade(texto) {
  const limpo = texto.trim();
  const numero = Number(limpo);
  if (!/^[0-9]+$/.test(limpo) || numero < 1 || numero > QUANTIDADE_MAXIMA) {
    throw new Error(`Quantidade inválida. Digite um número inteiro de 1 a ${QUANTIDADE_MAXIMA}.`);
  }
  return numero;
}

// Soma preço x quantidade de todos os itens, em centavos.
export function calcularSubtotal(itens) {
  return itens.reduce((soma, item) => soma + item.precoCentavos * item.quantidade, 0);
}

// 10% do subtotal, arredondando a metade para cima, só com inteiros.
export function calcularDesconto(subtotalCentavos) {
  if (subtotalCentavos > LIMITE_DESCONTO_CENTAVOS) {
    return Math.floor((subtotalCentavos * 10 + 50) / 100);
  }
  return 0;
}

export function contarUnidades(itens) {
  return itens.reduce((soma, item) => soma + item.quantidade, 0);
}

// 123456 -> "R$ 1.234,56", sem passar por números com vírgula (float).
export function formatarReais(centavos) {
  const reais = Math.trunc(centavos / 100);
  const resto = String(centavos % 100).padStart(2, "0");
  return `R$ ${reais.toLocaleString("pt-BR")},${resto}`;
}
