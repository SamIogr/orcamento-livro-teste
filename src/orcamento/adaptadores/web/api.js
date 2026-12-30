// Conversa com a API do Calculador de Orçamento (Capítulos 18 e 29).
// Este é o único arquivo da página que sabe que existe um servidor.
// Fonte em TypeScript; o tsc gera o api.js que a página usa.
// Os tipos somem na execução: por isso cada resposta é CONFERIDA ao chegar.
const ENDERECO = "/api/v1/orcamentos";
// 6855 centavos -> "68.55": dinheiro vai no JSON como texto.
export function centavosParaTexto(centavos) {
    const reais = Math.floor(centavos / 100);
    const resto = String(centavos % 100).padStart(2, "0");
    return `${reais}.${resto}`;
}
function exigirObjeto(dado) {
    if (typeof dado !== "object" || dado === null || Array.isArray(dado)) {
        throw new Error("A API mandou uma resposta fora do formato esperado.");
    }
    return dado;
}
function exigir(campos, nome, tipo) {
    if (typeof campos[nome] !== tipo) {
        throw new Error(`A API mandou o campo "${nome}" fora do formato esperado.`);
    }
    return campos[nome];
}
export function lerTotais(dado) {
    const campos = exigirObjeto(dado);
    return {
        unidades: exigir(campos, "unidades", "number"),
        subtotal: exigir(campos, "subtotal", "string"),
        desconto: exigir(campos, "desconto", "string"),
        valor_final: exigir(campos, "valor_final", "string"),
    };
}
export function lerSalvo(dado) {
    return { numero: exigir(exigirObjeto(dado), "numero", "number") };
}
export function lerHistorico(dado) {
    if (!Array.isArray(dado)) {
        throw new Error("A API mandou uma resposta fora do formato esperado.");
    }
    return dado.map((item) => {
        const campos = exigirObjeto(item);
        return {
            numero: exigir(campos, "numero", "number"),
            data: exigir(campos, "data", "string"),
            produtos: exigir(campos, "produtos", "number"),
            valor_final: exigir(campos, "valor_final", "string"),
        };
    });
}
// --- Requisições ---
function paraCorpo(itens) {
    return JSON.stringify({
        itens: itens.map((item) => ({
            nome: item.nome,
            preco: centavosParaTexto(item.precoCentavos),
            quantidade: item.quantidade,
        })),
    });
}
// Faz a requisição e devolve o JSON da resposta, ainda sem conferir (unknown).
// Lança Error se o status não for 2xx; o fetch sozinho não lança.
async function pedir(endereco, opcoes = {}) {
    const resposta = await fetch(endereco, opcoes);
    if (!resposta.ok) {
        throw new Error(resposta.status === 422
            ? "O servidor recusou os dados do orçamento."
            : `O servidor respondeu com o erro ${resposta.status}.`);
    }
    return resposta.json();
}
const ENVIO_JSON = { method: "POST", headers: { "Content-Type": "application/json" } };
// Pede os totais ao servidor, sem salvar nada.
export async function calcularNoServidor(itens) {
    return lerTotais(await pedir(`${ENDERECO}/calculo`, { ...ENVIO_JSON, body: paraCorpo(itens) }));
}
// Envia os itens; o servidor refaz as contas, salva e devolve o orçamento numerado.
export async function salvarOrcamento(itens) {
    return lerSalvo(await pedir(ENDERECO, { ...ENVIO_JSON, body: paraCorpo(itens) }));
}
// Busca o resumo de todos os orçamentos salvos.
export async function buscarHistorico() {
    return lerHistorico(await pedir(ENDERECO));
}
