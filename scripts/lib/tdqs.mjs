// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

// Funções puras da avaliação TDQS (`exportar-tools.mjs --tdqs`): argumentos, recorte, ambiente do
// processo filho, classificação de falhas, redação de segredos, resumo em Markdown e comparação.
// Nada aqui faz rede, lê arquivo ou executa processo; tudo é testado em scripts/test/tdqs.test.mjs.

/** Site hospedado do TDQS: fixo no código, nunca vindo de argumento ou ambiente. */
export const TDQS_SITE = "https://tdqs.dev";
export const CONECTORES = Object.freeze(["whatsapp"]);
/** Teto de cada chamada ao `tdqs` (o CLI espera até 10 min pelo relatório hospedado). */
export const TDQS_TIMEOUT_MS = 12 * 60 * 1000;
const LIMITE_MENSAGEM = 300;

export class ErroUso extends Error {
  constructor(mensagem) {
    super(mensagem);
    this.name = "ErroUso";
  }
}

/**
 * Lê os argumentos do exportar-tools. Mantém as formas antigas (conector posicional, arquivo
 * `.json`/`.md` de saída, `--com-escrita`, `--relatorio`) e acrescenta `--tdqs` e
 * `--tdqs-comparar=<arquivo.json>`. Argumentos que começam com `--` nunca viram arquivo de saída, e
 * opções desconhecidas voltam em `ignoradas` (o script só avisa, como fazia antes).
 */
export function lerArgumentos(argv) {
  const posicionais = argv.filter((a) => !a.startsWith("--"));
  const opcoes = argv.filter((a) => a.startsWith("--"));
  const conhecidas = new Set(["--com-escrita", "--relatorio", "--tdqs"]);
  const ignoradas = [];
  let comparar = null;
  for (const opcao of opcoes) {
    if (opcao.startsWith("--tdqs-comparar=")) {
      comparar = opcao.slice("--tdqs-comparar=".length);
      if (!comparar.endsWith(".json")) throw new ErroUso("--tdqs-comparar espera um arquivo .json");
    } else if (!conhecidas.has(opcao)) {
      // Como antes desta mudança, opção desconhecida não interrompe a exportação; só avisa.
      ignoradas.push(opcao);
    }
  }
  const tdqs = opcoes.includes("--tdqs");
  if (comparar !== null && !tdqs) throw new ErroUso("--tdqs-comparar só vale junto com --tdqs");
  return {
    conector: posicionais.find((a) => !a.endsWith(".json") && !a.endsWith(".md")) ?? "todos",
    comEscrita: opcoes.includes("--com-escrita"),
    relatorio: opcoes.includes("--relatorio"),
    arquivoSaida: posicionais.find((a) => a.endsWith(".json") || a.endsWith(".md")) ?? null,
    tdqs,
    comparar,
    ignoradas,
  };
}

/** Valida o recorte e devolve os conectores e o modo que vão para os metadados. */
export function validarRecorte({ conector, comEscrita, comparar = null }) {
  if (conector !== "todos" && !CONECTORES.includes(conector)) {
    throw new ErroUso(`Conector inválido: ${conector}. Use: todos, ${CONECTORES.join(", ")}`);
  }
  if (comparar !== null && conector === "todos") {
    throw new ErroUso("--tdqs-comparar compara um conector só; informe o conector");
  }
  return {
    conectores: conector === "todos" ? [...CONECTORES] : [conector],
    modo: comEscrita ? "com-escrita" : "read-only",
  };
}

/** Argumentos do `tdqs` (sem shell): `lint` é local; `score` usa o site hospedado. */
export function montarArgumentosTdqs({ binario, comando, arquivoTools, nomeServidor, arquivoSaida }) {
  const comuns = ["--file", arquivoTools, "--server-name", nomeServidor, "--format", "json", "--output", arquivoSaida];
  if (comando === "lint") return [binario, "lint", ...comuns, "--fail-on", "never"];
  if (comando === "score") return [binario, "score", ...comuns, "--hosted", TDQS_SITE];
  throw new ErroUso(`Comando tdqs desconhecido: ${comando}`);
}

const VARIAVEIS_REPASSADAS = [
  "PATH",
  "HOME",
  "USERPROFILE",
  "SystemRoot",
  "TEMP",
  "TMP",
  "HTTPS_PROXY",
  "HTTP_PROXY",
  "NO_PROXY",
  "NODE_USE_ENV_PROXY",
  "NODE_EXTRA_CA_CERTS",
];

/**
 * Ambiente mínimo do processo filho: o necessário para o Node rodar e alcançar a rede, mais a
 * chave. Nada de `TDQS_BASE_URL`/`TDQS_MODEL` ou outros segredos do shell de quem roda.
 */
export function ambienteFilho(env, { comChave }) {
  const filho = {};
  for (const nome of VARIAVEIS_REPASSADAS) {
    if (env[nome]) filho[nome] = env[nome];
  }
  if (comChave && env.TDQS_API_KEY) filho.TDQS_API_KEY = env.TDQS_API_KEY;
  return filho;
}

/** Remove a chave (pelo valor e pelo formato `tdqs_…`) e cabeçalhos de autorização de um texto. */
export function redigir(texto, chave) {
  let limpo = String(texto ?? "");
  if (chave && chave.length >= 8) limpo = limpo.split(chave).join("***");
  return limpo
    .replace(/\btdqs_[A-Za-z0-9_-]+/gu, "tdqs_***")
    .replace(/\b(Bearer)\s+[^\s"',;]+/giu, "$1 ***")
    .replace(/(authorization["']?\s*[:=]\s*["']?)[^\s"',;]+/giu, "$1***");
}

function primeiraLinhaUtil(stderr) {
  const linhas = String(stderr ?? "")
    .split(/\r?\n/u)
    .map((l) => l.trim())
    .filter((l) => l !== "" && !/^(hosted report|report): /u.test(l) && !/^\((node:\d+|Use `node)/u.test(l));
  const linha = linhas[0] ?? "";
  return linha.length > LIMITE_MENSAGEM ? `${linha.slice(0, LIMITE_MENSAGEM)}…` : linha;
}

/**
 * Traduz o término de uma chamada ao `tdqs` numa falha objetiva. `codigo` é o exit code
 * (0 ok, 1 limiar, 2 uso/rede/auth/cota/modelo); `estourou` indica o timeout deste script.
 * Devolve `null` quando deu certo.
 */
export function classificarFalha({ codigo, stderr = "", estourou = false, erro = null, chave = null }) {
  if (codigo === 0 && !estourou && erro === null) return null;
  const detalhe = redigir(primeiraLinhaUtil(stderr) || (erro?.message ?? ""), chave);
  const texto = String(stderr ?? "");
  let tipo = "desconhecido";
  let mensagem = "o tdqs terminou com erro";
  if (estourou || /did not finish within/u.test(texto)) {
    tipo = "timeout";
    mensagem = "o tdqs não terminou dentro do prazo";
  } else if (/needs that site's API key/u.test(texto)) {
    tipo = "auth";
    mensagem = "TDQS_API_KEY não definida";
  } else if (/\b(401|403)\b/u.test(texto)) {
    tipo = "auth";
    mensagem = "o tdqs.dev recusou a chave (TDQS_API_KEY inválida ou revogada)";
  } else if (/\b429\b/u.test(texto)) {
    tipo = "cota";
    mensagem = "cota diária do tdqs.dev esgotada (30 chamadas por conta)";
  } else if (/fetch failed|ENOTFOUND|ECONNREFUSED|ECONNRESET|ETIMEDOUT|EAI_AGAIN|TimeoutError|aborted/iu.test(texto)) {
    tipo = "rede";
    mensagem = "falha de rede ao falar com o tdqs.dev";
  } else if (/\b5\d\d\b/u.test(texto) && /hosted API/u.test(texto)) {
    tipo = "servidor";
    mensagem = "o tdqs.dev respondeu com erro interno";
  } else if (erro?.code === "ENOENT") {
    tipo = "ambiente";
    mensagem = "não foi possível executar o tdqs (rode npm ci)";
  } else if (codigo === 1) {
    tipo = "limiar";
    mensagem = "o tdqs indicou nota abaixo do limiar";
  }
  return { tipo, mensagem, detalhe };
}

/** URL do relatório hospedado, só se for do próprio tdqs.dev. */
export function extrairUrlRelatorio(stderr) {
  const m = /^report: (\S+)\s*$/mu.exec(String(stderr ?? ""));
  if (!m) return null;
  try {
    const url = new URL(m[1]);
    return url.origin === TDQS_SITE ? url.href : null;
  } catch {
    return null;
  }
}

/** Nome-base dos arquivos de saída; o timestamp perde `:` e `.` (inválidos no Windows). */
export function nomeBase({ conector, modo, timestamp }) {
  return `${conector}-${modo}-${timestamp.replace(/[:.]/gu, "-")}`;
}

export function montarMetadados({ conector, modo, totalFerramentas, timestamp, versaoTdqs }) {
  return {
    conector,
    modo,
    totalFerramentas,
    timestamp,
    versaoTdqs,
    site: TDQS_SITE,
  };
}

function contarLint(lint) {
  const findings = Array.isArray(lint?.findings) ? lint.findings : [];
  const conta = (s) => findings.filter((f) => f.severity === s).length;
  return { erros: conta("error"), avisos: conta("warning"), notas: conta("info") };
}

/** Resumo compacto de um resultado (o JSON gravado por conector). */
export function resumirResultado(resultado) {
  const { metadados, lint, score, falha } = resultado;
  const servidor = score?.serverScore;
  return {
    conector: metadados.conector,
    modo: metadados.modo,
    totalFerramentas: metadados.totalFerramentas,
    tier: servidor?.overallTier ?? null,
    nota: typeof servidor?.overallScore === "number" ? servidor.overallScore : null,
    lint: lint ? contarLint(lint) : null,
    piores: Array.isArray(score?.tools)
      ? [...score.tools]
          .sort((a, b) => a.tdqs - b.tdqs || a.name.localeCompare(b.name))
          .slice(0, 3)
          .map((t) => ({ nome: t.name, tier: t.tier, tdqs: t.tdqs }))
      : [],
    falha: falha ?? null,
  };
}

const celula = (v) =>
  String(v ?? "-")
    .replace(/\s+/gu, " ")
    .replace(/\\/gu, "\\\\")
    .replace(/\|/gu, "\\|");

/** Markdown enxuto para o terminal, o arquivo `.md` e o `GITHUB_STEP_SUMMARY`. */
export function gerarResumoMarkdown({ timestamp, versaoTdqs, resultados, comparacao = null }) {
  const linhas = [
    "## Avaliação TDQS",
    "",
    `- **Quando:** ${timestamp}`,
    `- **mcp-tdqs:** ${versaoTdqs} (${TDQS_SITE})`,
    "",
    "| Conector | Modo | Ferramentas | Nota | Lint (erros/avisos) | Situação |",
    "| --- | --- | --- | --- | --- | --- |",
  ];
  for (const r of resultados.map(resumirResultado)) {
    const nota = r.nota === null ? "-" : `${r.tier} ${r.nota.toFixed(1)}`;
    const lint = r.lint ? `${r.lint.erros}/${r.lint.avisos}` : "-";
    const situacao = r.falha ? `falhou: ${r.falha.mensagem}` : "ok";
    linhas.push(
      `| \`${celula(r.conector)}\` | ${r.modo} | ${r.totalFerramentas ?? "-"} | ${nota} | ${lint} | ${celula(situacao)} |`,
    );
  }
  const comPiores = resultados.map(resumirResultado).filter((r) => r.piores.length > 0);
  if (comPiores.length > 0) {
    linhas.push("", "### Ferramentas com menor nota", "");
    for (const r of comPiores) {
      const lista = r.piores.map((p) => `\`${celula(p.nome)}\` ${p.tier} ${p.tdqs.toFixed(1)}`).join(", ");
      linhas.push(`- **${celula(r.conector)}:** ${lista}`);
    }
  }
  if (comparacao) linhas.push("", ...linhasComparacao(comparacao));
  return `${linhas.join("\n")}\n`;
}

function linhasComparacao(c) {
  const fmt = (n) => (n === null ? "-" : n.toFixed(1));
  const delta = c.delta === null ? "-" : `${c.delta > 0 ? "+" : ""}${c.delta.toFixed(1)}`;
  const linhas = [
    "### Comparação com a execução anterior",
    "",
    `- **Nota:** ${c.tierAnterior ?? "-"} ${fmt(c.notaAnterior)} → ${c.tierAtual ?? "-"} ${fmt(c.notaAtual)} (${delta})`,
  ];
  if (c.ferramentas.length > 0) {
    linhas.push("", "| Ferramenta | Antes | Depois |", "| --- | --- | --- |");
    for (const f of c.ferramentas) linhas.push(`| \`${celula(f.nome)}\` | ${fmt(f.antes)} | ${fmt(f.depois)} |`);
  } else {
    linhas.push("- **Ferramentas:** nenhuma mudou de nota");
  }
  return linhas;
}

const texto = (v) =>
  String(v ?? "")
    .replace(/\s+/gu, " ")
    .trim();

function linhasServidor(servidor) {
  const linhas = [];
  if (servidor.coherenceSummary) linhas.push(`- **Coerência:** ${texto(servidor.coherenceSummary)}`);
  for (const risco of servidor.shadowingRisks ?? []) {
    linhas.push(`- **Sombreamento:** \`${risco.tool}\` x \`${risco.cheaperSibling}\`: ${texto(risco.justification)}`);
  }
  return linhas;
}

function achadosPorFerramenta(findings) {
  const achados = new Map();
  for (const f of findings) {
    if (!f.tool) continue;
    achados.set(f.tool, [...(achados.get(f.tool) ?? []), `${f.severity} ${f.rule}`]);
  }
  return achados;
}

function linhasFerramenta(t, achados) {
  const notas = Object.entries(t.scores ?? {})
    .map(([d, n]) => `${d.split("_")[0]} ${n}`)
    .join(", ");
  const linhas = ["", `#### \`${t.name}\` ${t.tier} ${Number(t.tdqs).toFixed(1)}`, "", `- **Notas:** ${notas}`];
  const flags = [...(t.flags ?? []), ...(t.serverFlags ?? [])];
  if (flags.length > 0) linhas.push(`- **Sinais:** ${flags.join(", ")}`);
  if (achados) linhas.push(`- **Lint:** ${achados.join(", ")}`);
  for (const [dimensao, j] of Object.entries(t.justifications ?? {})) {
    if (typeof j?.score === "number" && j.score < 4)
      linhas.push(`- **${dimensao} (${j.score}):** ${texto(j.justification)}`);
  }
  return linhas;
}

function linhasConector(r, piores) {
  const { conector, modo } = r.metadados;
  const achados = achadosPorFerramenta(r.lint?.findings ?? []);
  const ordenadas = [...(r.score.tools ?? [])]
    .sort((a, b) => a.tdqs - b.tdqs || a.name.localeCompare(b.name))
    .slice(0, piores);
  return [
    `### ${conector} (${modo})`,
    "",
    ...linhasServidor(r.score.serverScore ?? {}),
    ...ordenadas.flatMap((t) => linhasFerramenta(t, achados.get(t.name))),
    "",
  ];
}

/**
 * Detalhes para quem vai melhorar as definições: as `piores` ferramentas de cada conector com as
 * notas por dimensão, as justificativas das dimensões abaixo de 4 e os achados do lint, mais a
 * coerência do servidor. É o que o workflow grava no log (o artifact nem sempre é acessível).
 */
export function gerarDetalhesMarkdown(resultados, { piores = 5 } = {}) {
  const linhas = ["## Detalhes para revisão", ""];
  for (const r of resultados) {
    if (r.score) linhas.push(...linhasConector(r, piores));
  }
  return `${linhas.join("\n").replace(/\n{3,}/gu, "\n\n")}\n`;
}

/**
 * Compara dois resultados do mesmo recorte. Recusa recortes diferentes (conector, modo ou total
 * de ferramentas), para nunca misturar, por exemplo, as 33 de leitura com as 77 do ERP.
 */
export function compararResultados(anterior, atual) {
  const a = anterior?.metadados;
  const b = atual?.metadados;
  if (!a || !b) throw new ErroUso("O arquivo de comparação não tem metadados do exportar-tools --tdqs");
  for (const campo of ["conector", "modo", "totalFerramentas"]) {
    if (a[campo] !== b[campo]) {
      throw new ErroUso(`Recortes diferentes (${campo}: ${a[campo]} x ${b[campo]}); a comparação foi recusada`);
    }
  }
  if (!anterior.score || !atual.score) throw new ErroUso("Os dois arquivos precisam ter a nota (score) para comparar");
  const notas = (score) => new Map((score.tools ?? []).map((t) => [t.name, t.tdqs]));
  const antes = notas(anterior.score);
  const depois = notas(atual.score);
  const nomes = [...new Set([...antes.keys(), ...depois.keys()])].sort((x, y) => x.localeCompare(y));
  const ferramentas = nomes
    .map((nome) => ({ nome, antes: antes.get(nome) ?? null, depois: depois.get(nome) ?? null }))
    .filter((f) => f.antes !== f.depois);
  const notaAnterior = anterior.score.serverScore?.overallScore ?? null;
  const notaAtual = atual.score.serverScore?.overallScore ?? null;
  return {
    notaAnterior,
    notaAtual,
    delta: notaAnterior === null || notaAtual === null ? null : Math.round((notaAtual - notaAnterior) * 10) / 10,
    tierAnterior: anterior.score.serverScore?.overallTier ?? null,
    tierAtual: atual.score.serverScore?.overallTier ?? null,
    ferramentas,
  };
}

/** Exit code do exportar-tools --tdqs: 0 se todos os conectores foram avaliados, 1 se algum falhou. */
export function codigoSaida(resultados) {
  return resultados.some((r) => r.falha) ? 1 : 0;
}
