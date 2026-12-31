// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

import { execFile, execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { delimiter, dirname, isAbsolute, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { enxugarFerramenta } from "@mcp-imobiliarias/core/server.js";
import {
  ambienteFilho,
  classificarFalha,
  codigoSaida,
  compararResultados,
  ErroUso,
  extrairUrlRelatorio,
  gerarDetalhesMarkdown,
  gerarResumoMarkdown,
  lerArgumentos,
  montarArgumentosTdqs,
  montarMetadados,
  nomeBase,
  redigir,
  TDQS_TIMEOUT_MS,
  validarRecorte,
} from "./lib/tdqs.mjs";

/** uv no PATH (só entradas absolutas) ou nos locais de instalação comuns; senão, a .venv de mcp/. */
function resolverExecutavelWhatsapp() {
  const nomeUv = process.platform === "win32" ? "uv.exe" : "uv";
  const dirsPath = (process.env.PATH ?? "").split(delimiter).filter((dir) => isAbsolute(dir));

  const candidatosUv = [
    ...dirsPath.map((dir) => join(dir, nomeUv)),
    ...(process.platform === "win32"
      ? [
          process.env.LOCALAPPDATA ? join(process.env.LOCALAPPDATA, "Microsoft", "WinGet", "Links", "uv.exe") : "",
          process.env.USERPROFILE ? join(process.env.USERPROFILE, ".local", "bin", "uv.exe") : "",
          process.env.USERPROFILE ? join(process.env.USERPROFILE, "scoop", "shims", "uv.exe") : "",
          process.env.USERPROFILE ? join(process.env.USERPROFILE, ".cargo", "bin", "uv.exe") : "",
          String.raw`C:\Program Files\uv\uv.exe`,
        ]
      : ["/usr/local/bin/uv", "/usr/bin/uv", process.env.HOME ? join(process.env.HOME, ".local", "bin", "uv") : ""]),
  ];

  for (const caminho of candidatosUv) {
    if (caminho && existsSync(caminho)) {
      return { comando: resolve(caminho), tipo: "uv" };
    }
  }

  const pythonVenv =
    process.platform === "win32"
      ? resolve("mcp", ".venv", "Scripts", "python.exe")
      : resolve("mcp", ".venv", "bin", "python");

  if (existsSync(pythonVenv)) {
    return { comando: pythonVenv, tipo: "python" };
  }

  throw new Error("Não foi possível localizar o 'uv' no PATH nem uma '.venv' em mcp/. Instale o uv ou crie a venv.");
}

/** Ambiente mínimo do Python: PATH fixo e só as variáveis que o servidor exige para subir. */
function construirAmbienteWhatsapp(incluirEscrita) {
  const pathEstatico =
    process.platform === "win32" ? String.raw`C:\Windows\System32;C:\Windows` : "/usr/local/bin:/usr/bin:/bin";

  return {
    PATH: pathEstatico,
    ...(process.env.SystemRoot ? { SystemRoot: process.env.SystemRoot } : {}),
    ...(process.env.USERPROFILE ? { USERPROFILE: process.env.USERPROFILE } : {}),
    ...(process.env.LOCALAPPDATA ? { LOCALAPPDATA: process.env.LOCALAPPDATA } : {}),
    ...(process.env.HOME ? { HOME: process.env.HOME } : {}),
    WA_MCP_TOKEN: "exportacao-tdqs-".repeat(3),
    // "Com escrita" aqui são os opcionais ligados: só então existem transcrever_audios e ver_midia.
    ...(incluirEscrita
      ? { WA_TRANSCRICAO_URL: "http://localhost:8080/v1/audio/transcriptions", WA_MIDIAS: "midias" }
      : {}),
  };
}

function exportarWhatsapp(incluirEscrita) {
  const py = [
    "import asyncio, json",
    "from server import mcp",
    "tools = asyncio.run(mcp.list_tools())",
    "print(json.dumps([t.model_dump(by_alias=True, exclude_none=True) for t in tools], ensure_ascii=False))",
  ].join("; ");

  const { comando, tipo } = resolverExecutavelWhatsapp();
  const stdout =
    tipo === "uv"
      ? execFileSync(comando, ["run", "--directory", "mcp", "python", "-c", py], {
          encoding: "utf-8",
          env: construirAmbienteWhatsapp(incluirEscrita),
        })
      : execFileSync(comando, ["-c", py], {
          cwd: resolve("mcp"),
          encoding: "utf-8",
          env: construirAmbienteWhatsapp(incluirEscrita),
        });

  return JSON.parse(stdout).map((tool) => enxugarFerramenta(tool));
}

function gerarRelatorioMarkdown(conector, tools, incluirEscrita) {
  const linhas = [
    `# Relatório de Ferramentas — ${conector}`,
    "",
    `- **Modo:** ${incluirEscrita ? "Leitura + Escrita" : "Somente Leitura"}`,
    `- **Total de ferramentas:** ${tools.length}`,
    "",
    "| Ferramenta | Modo | Descrição |",
    "| --- | --- | --- |",
  ];

  for (const tool of tools) {
    const somenteLeitura = tool.annotations?.readOnlyHint !== false;
    const modo = somenteLeitura ? "Leitura" : "Escrita";
    const desc = (tool.description ?? "").replace(/\s+/gu, " ").replace(/\\/gu, "\\\\").replace(/\|/gu, "\\|");
    linhas.push(`| \`${tool.name}\` | ${modo} | ${desc} |`);
  }

  return `${linhas.join("\n")}\n`;
}

// --- Avaliação TDQS (--tdqs) -------------------------------------------------------------------
// Só lê as definições exportadas acima: nunca altera código de ferramenta.

const DIR_TDQS = ".tdqs";
const PACOTE_TDQS = resolve(dirname(fileURLToPath(import.meta.url)), "..", "node_modules", "mcp-tdqs");

function localizarTdqs() {
  const manifesto = join(PACOTE_TDQS, "package.json");
  const binario = join(PACOTE_TDQS, "bin", "tdqs.js");
  if (!existsSync(manifesto) || !existsSync(binario)) {
    throw new ErroUso("mcp-tdqs não encontrado em node_modules; rode npm ci");
  }
  return { binario, versao: JSON.parse(readFileSync(manifesto, "utf-8")).version };
}

// Executa o próprio Node com o caminho do CLI: sem shell, sem npx e sem o shim .cmd do Windows.
function executarTdqs(argumentos, env) {
  return new Promise((concluir) => {
    execFile(
      process.execPath,
      argumentos,
      { env, timeout: TDQS_TIMEOUT_MS, windowsHide: true, maxBuffer: 16 * 1024 * 1024, encoding: "utf-8" },
      (erro, _stdout, stderr) => {
        if (!erro) return concluir({ codigo: 0, stderr, estourou: false, erro: null });
        const codigo = typeof erro.code === "number" ? erro.code : null;
        concluir({ codigo, stderr, estourou: Boolean(erro.killed), erro: codigo === null ? erro : null });
      },
    );
  });
}

function lerJsonSeExistir(caminho) {
  if (!existsSync(caminho)) return null;
  const dados = JSON.parse(readFileSync(caminho, "utf-8"));
  rmSync(caminho, { force: true });
  return dados;
}

async function avaliarConector({ conector, modo, tools, timestamp, tdqs }) {
  const base = join(DIR_TDQS, nomeBase({ conector, modo, timestamp }));
  const arquivoTools = resolve(`${base}.tools.json`);
  writeFileSync(arquivoTools, `${JSON.stringify(tools, null, 2)}\n`, "utf-8");
  const chave = process.env.TDQS_API_KEY;

  const rodar = async (comando) => {
    const arquivoSaida = resolve(`${base}.${comando}.tmp.json`);
    const argumentos = montarArgumentosTdqs({
      binario: tdqs.binario,
      comando,
      arquivoTools,
      nomeServidor: conector,
      arquivoSaida,
    });
    const execucao = await executarTdqs(argumentos, ambienteFilho(process.env, { comChave: comando === "score" }));
    return {
      relatorio: execucao.codigo === 0 ? lerJsonSeExistir(arquivoSaida) : null,
      falha: classificarFalha({ ...execucao, chave }),
      url: extrairUrlRelatorio(execucao.stderr),
    };
  };

  // O lint é local e gratuito: o artifact tem conteúdo mesmo se a nota hospedada falhar.
  const lint = await rodar("lint");
  const score = await rodar("score");
  return {
    metadados: montarMetadados({
      conector,
      modo,
      totalFerramentas: tools.length,
      timestamp,
      versaoTdqs: tdqs.versao,
    }),
    urlRelatorio: score.url,
    falha: score.falha ?? lint.falha,
    lint: lint.relatorio,
    score: score.relatorio,
  };
}

function falhaDeExportacao({ conector, modo, timestamp, tdqs, erro }) {
  return {
    metadados: montarMetadados({ conector, modo, totalFerramentas: null, timestamp, versaoTdqs: tdqs.versao }),
    urlRelatorio: null,
    falha: {
      tipo: "ambiente",
      mensagem: "não foi possível exportar as ferramentas",
      detalhe: redigir(
        String(erro?.message ?? erro)
          .split("\n")[0]
          .slice(0, 300),
        process.env.TDQS_API_KEY,
      ),
    },
    lint: null,
    score: null,
  };
}

function gravarResultado(resultado, timestamp) {
  const { conector, modo } = resultado.metadados;
  const arquivo = join(DIR_TDQS, `${nomeBase({ conector, modo, timestamp })}.json`);
  writeFileSync(arquivo, `${JSON.stringify(resultado, null, 2)}\n`, "utf-8");
  return arquivo;
}

function gravarArquivosExportacao(conector, tools, opcoes, alvos) {
  const { arquivoSaida, relatorio, comEscrita } = opcoes;
  if (!arquivoSaida?.endsWith(".md")) {
    const arquivoJson = alvos.length === 1 && arquivoSaida ? arquivoSaida : `tools-${conector}.json`;
    writeFileSync(arquivoJson, `${JSON.stringify(tools, null, 2)}\n`, "utf-8");
    console.log(`Exportadas ${tools.length} ferramentas de ${conector} para ${arquivoJson}`);
  }

  if (relatorio || arquivoSaida?.endsWith(".md")) {
    const arquivoMd =
      alvos.length === 1 && arquivoSaida?.endsWith(".md") ? arquivoSaida : `relatorio-tools-${conector}.md`;
    writeFileSync(arquivoMd, gerarRelatorioMarkdown(conector, tools, comEscrita), "utf-8");
    console.log(`Relatório Markdown de ${conector} gerado em ${arquivoMd}`);
  }
}

const EXPORTADORES = {
  whatsapp: exportarWhatsapp,
};

async function main() {
  let opcoes;
  let recorte;
  let tdqs = null;
  try {
    opcoes = lerArgumentos(process.argv.slice(2));
    recorte = validarRecorte(opcoes);
    if (opcoes.tdqs) {
      if (!process.env.TDQS_API_KEY) {
        throw new ErroUso("--tdqs precisa da chave do tdqs.dev na variável de ambiente TDQS_API_KEY");
      }
      tdqs = localizarTdqs();
    }
  } catch (erro) {
    if (!(erro instanceof ErroUso)) throw erro;
    console.error(erro.message);
    process.exit(1);
  }
  for (const opcao of opcoes.ignoradas) console.error(`Opção ignorada: ${opcao}`);

  const alvos = recorte.conectores;
  const resultados = [];
  const timestamp = new Date().toISOString();
  if (tdqs) mkdirSync(DIR_TDQS, { recursive: true });

  for (const conector of alvos) {
    if (!tdqs) {
      // Sem --tdqs: exatamente o comportamento anterior (local e offline).
      gravarArquivosExportacao(conector, EXPORTADORES[conector](opcoes.comEscrita), opcoes, alvos);
      continue;
    }

    let tools;
    try {
      tools = EXPORTADORES[conector](opcoes.comEscrita);
    } catch (erro) {
      // Em "todos", um conector que não exporta não derruba os demais.
      const resultado = falhaDeExportacao({ conector, modo: recorte.modo, timestamp, tdqs, erro });
      resultados.push(resultado);
      console.error(`TDQS ${conector}: ${resultado.falha.mensagem} (${resultado.falha.detalhe})`);
      gravarResultado(resultado, timestamp);
      continue;
    }
    gravarArquivosExportacao(conector, tools, opcoes, alvos);

    console.error(`TDQS ${conector} (${recorte.modo}, ${tools.length} ferramentas): avaliando no tdqs.dev...`);
    const resultado = await avaliarConector({ conector, modo: recorte.modo, tools, timestamp, tdqs });
    resultados.push(resultado);
    const arquivo = gravarResultado(resultado, timestamp);
    if (resultado.falha) {
      console.error(
        `TDQS ${conector}: ${resultado.falha.mensagem}${resultado.falha.detalhe ? ` (${resultado.falha.detalhe})` : ""}`,
      );
    }
    console.error(`TDQS ${conector}: resultado em ${arquivo}`);
  }

  if (!tdqs) return;

  let comparacao = null;
  let comparacaoFalhou = false;
  if (opcoes.comparar) {
    try {
      comparacao = compararResultados(JSON.parse(readFileSync(opcoes.comparar, "utf-8")), resultados[0]);
    } catch (erro) {
      comparacaoFalhou = true;
      console.error(`Comparação TDQS recusada: ${erro.message}`);
    }
  }

  const resumo = `${gerarResumoMarkdown({ timestamp, versaoTdqs: tdqs.versao, resultados, comparacao })}\n${gerarDetalhesMarkdown(resultados)}`;
  const arquivoResumo = join(DIR_TDQS, `resumo-${timestamp.replace(/[:.]/gu, "-")}.md`);
  writeFileSync(arquivoResumo, resumo, "utf-8");
  process.stdout.write(resumo);
  console.error(`Resumo TDQS em ${arquivoResumo}`);
  process.exitCode = comparacaoFalhou ? 1 : codigoSaida(resultados);
}

await main();
