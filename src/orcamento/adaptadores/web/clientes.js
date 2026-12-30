// Página do cadastro de clientes (Capítulo 19).
// O cookie da sessão é HttpOnly: este código nunca o vê. O navegador o envia
// sozinho em cada fetch para o mesmo endereço.

const API = "/api/v1";
const situacao = document.querySelector("#situacao");

async function pedir(caminho, opcoes = {}) {
  const resposta = await fetch(API + caminho, {
    ...opcoes,
    headers: { "Content-Type": "application/json" },
  });
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => ({}));
    const detalhe = typeof corpo.detail === "string" ? corpo.detail : "dados inválidos.";
    if (resposta.status === 401) mostrarEntrada();
    throw new Error(detalhe);
  }
  return resposta.status === 204 ? null : resposta.json();
}

function avisar(texto) {
  situacao.textContent = texto;
}

function mostrarEntrada() {
  document.querySelector("#secao-entrada").hidden = false;
  document.querySelector("#area-logada").hidden = true;
}

async function mostrarAreaLogada(usuario) {
  document.querySelector("#quem").textContent = usuario;
  document.querySelector("#secao-entrada").hidden = true;
  document.querySelector("#area-logada").hidden = false;
  await carregarClientes();
}

function botao(texto, aoClicar) {
  const elemento = document.createElement("button");
  elemento.type = "button";
  elemento.className = "secundario";
  elemento.textContent = texto;
  elemento.addEventListener("click", aoClicar);
  return elemento;
}

async function carregarClientes() {
  const clientes = await pedir("/clientes");
  const corpo = document.querySelector("#corpo-clientes");
  corpo.replaceChildren();
  for (const cliente of clientes) {
    const linha = corpo.insertRow();
    linha.insertCell().textContent = cliente.numero;
    linha.insertCell().textContent = cliente.nome; // textContent: nome nunca vira HTML
    const acoes = linha.insertCell();
    acoes.className = "acoes";
    const copia = document.createElement("a");
    copia.href = `${API}/clientes/${cliente.numero}/copia`;
    copia.textContent = "Cópia dos dados";
    acoes.append(
      copia,
      botao("Corrigir", () => corrigir(cliente.numero)),
      botao("Eliminar", () => eliminar(cliente.numero, cliente.nome)),
    );
  }
  document.querySelector("#sem-clientes").hidden = clientes.length > 0;
}

async function corrigir(numero) {
  const atual = await pedir(`/clientes/${numero}`);
  const nome = prompt("Nome:", atual.nome);
  const contato = prompt("E-mail ou telefone com DDD:", atual.contato);
  if (nome === null || contato === null) return;
  await pedir(`/clientes/${numero}`, { method: "PUT", body: JSON.stringify({ nome, contato }) });
  avisar(`Cliente nº ${numero} corrigido.`);
  await carregarClientes();
}

async function eliminar(numero, nome) {
  if (!confirm(`Eliminar o cadastro de ${nome}? Os orçamentos ficam, sem o nome.`)) return;
  await pedir(`/clientes/${numero}`, { method: "DELETE" });
  avisar(`Cadastro nº ${numero} eliminado.`);
  await carregarClientes();
}

function tratar(evento, acao) {
  evento.preventDefault();
  acao().catch((erro) => avisar(erro.message));
}

document.querySelector("#form-entrada").addEventListener("submit", (evento) =>
  tratar(evento, async () => {
    const usuario = document.querySelector("#usuario").value;
    const campoSenha = document.querySelector("#senha");
    const corpo = JSON.stringify({ usuario, senha: campoSenha.value });
    campoSenha.value = ""; // a senha não fica na página
    await pedir("/sessao", { method: "POST", body: corpo });
    avisar("");
    const sessao = await pedir("/sessao");
    await mostrarAreaLogada(sessao.usuario);
  }),
);

document.querySelector("#form-cliente").addEventListener("submit", (evento) =>
  tratar(evento, async () => {
    const formulario = evento.target;
    const corpo = JSON.stringify({
      nome: formulario.nome.value,
      contato: formulario.contato.value,
    });
    const cliente = await pedir("/clientes", { method: "POST", body: corpo });
    formulario.reset();
    avisar(`Cliente nº ${cliente.numero} cadastrado.`);
    await carregarClientes();
  }),
);

document.querySelector("#sair").addEventListener("click", () =>
  pedir("/sessao", { method: "DELETE" })
    .then(() => {
      mostrarEntrada();
      avisar("Sessão encerrada.");
    })
    .catch((erro) => avisar(erro.message)),
);

// Ao abrir a página: se a sessão ainda vale, entra direto.
pedir("/sessao")
  .then((sessao) => mostrarAreaLogada(sessao.usuario))
  .catch(() => mostrarEntrada());
