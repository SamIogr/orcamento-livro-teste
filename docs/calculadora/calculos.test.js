// Testes das regras de negócio em JavaScript, com o executor de testes do próprio Node.js.
// Rodar na pasta web/: node --test
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  calcularDesconto,
  calcularSubtotal,
  contarUnidades,
  converterPreco,
  converterQuantidade,
  formatarReais,
} from "./calculos.js";

test("converte preços com vírgula ou ponto em centavos", () => {
  assert.equal(converterPreco("75,50"), 7550);
  assert.equal(converterPreco(" 75.5 "), 7550);
  assert.equal(converterPreco("150"), 15000);
  assert.equal(converterPreco("0,99"), 99);
});

test("recusa preços inválidos, inclusive o separador de milhar", () => {
  for (const texto of ["1.500", "1.500,00", "abc", "-5", "NaN", "1e3", "", "12,345"]) {
    assert.throws(() => converterPreco(texto), /Preço inválido/, texto);
  }
});

test("quantidade precisa ser inteira de 1 a 10000", () => {
  assert.equal(converterQuantidade("3"), 3);
  for (const texto of ["0", "-3", "2,5", "abc", "10001"]) {
    assert.throws(() => converterQuantidade(texto), /Quantidade inválida/, texto);
  }
});

test("desconto só acima de R$ 200,00, com o caso de fronteira", () => {
  assert.equal(calcularDesconto(20000), 0);
  assert.equal(calcularDesconto(20001), 2000);
  assert.equal(calcularDesconto(21000), 2100);
});

test("68,55 x 3 dá desconto de 20,57, como no Python (metade para cima)", () => {
  const itens = [{ nome: "X", precoCentavos: 6855, quantidade: 3 }];
  const subtotal = calcularSubtotal(itens);
  assert.equal(subtotal, 20565);
  assert.equal(calcularDesconto(subtotal), 2057);
  assert.equal(subtotal - calcularDesconto(subtotal), 18508);
});

test("conta unidades e formata no padrão brasileiro", () => {
  const itens = [
    { nome: "Teclado", precoCentavos: 15000, quantidade: 2 },
    { nome: "Mouse", precoCentavos: 4590, quantidade: 1 },
  ];
  assert.equal(contarUnidades(itens), 3);
  assert.equal(formatarReais(34590), "R$ 345,90");
  assert.equal(formatarReais(123456), "R$ 1.234,56");
  assert.equal(formatarReais(5), "R$ 0,05");
});
