// Conversão do que a pessoa digita e formatação de reais (Capítulos 17, 18 e 29).
// As regras do desconto NÃO moram aqui: quem calcula é a API, em Python.
// Dinheiro em CENTAVOS inteiros: o JavaScript não tem um tipo decimal exato.
// Fonte em TypeScript; o tsc gera o formatos.js que a página usa (Capítulo 29).
export const QUANTIDADE_MAXIMA = 10000;
const SO_DIGITOS = /^[0-9]+$/; // sem a flag g: test() não guarda posição (Capítulo 29, seção 13)
// "75,50" ou "75.50" -> 7550. Lança um Error com mensagem clara se for inválido.
export function converterPreco(texto) {
    const limpo = texto.trim().replace(",", ".");
    const [inteira = "", centavos = "", ...sobra] = limpo.split(".");
    const valido = sobra.length === 0 &&
        SO_DIGITOS.test(inteira) &&
        (centavos === "" || (SO_DIGITOS.test(centavos) && centavos.length <= 2));
    if (!valido) {
        throw new Error("Preço inválido. Use só números, com vírgula ou ponto e até 2 casas.");
    }
    return Number(inteira) * 100 + Number(centavos.padEnd(2, "0"));
}
// "3" -> 3. Lança um Error se não for um inteiro de 1 a QUANTIDADE_MAXIMA.
export function converterQuantidade(texto) {
    const limpo = texto.trim();
    const numero = Number(limpo);
    if (!SO_DIGITOS.test(limpo) || numero < 1 || numero > QUANTIDADE_MAXIMA) {
        throw new Error(`Quantidade inválida. Digite um número inteiro de 1 a ${QUANTIDADE_MAXIMA}.`);
    }
    return numero;
}
// 123456 -> "R$ 1.234,56", sem passar por números com vírgula (float).
export function formatarReais(centavos) {
    const reais = Math.trunc(centavos / 100);
    const resto = String(centavos % 100).padStart(2, "0");
    return `R$ ${reais.toLocaleString("pt-BR")},${resto}`;
}
