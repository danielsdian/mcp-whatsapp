#!/usr/bin/env node
// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
/**
 * Gera a extensão do Claude Desktop (.mcpb) em dist-mcpb/.
 * Uso: npm run mcpb
 * O MCP Python vai com pyproject.toml e uv.lock gerados de mcp/requirements.txt
 * (só aceita hashes que já estão nele); o Desktop roda com `uv run --frozen`. Exige uv.
 * Depois de empacotar, sobe o servidor como o Desktop subiria (comando e env do manifesto,
 * campos opcionais sem substituir) e confere tools/list.
 * O .mcpb é um zip comum; para conferir com a CLI oficial: npx @anthropic-ai/mcpb validate <manifest>.
 */

import { execFileSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { Client } from "@modelcontextprotocol/client";
import { StdioClientTransport } from "@modelcontextprotocol/client/stdio";
import { zipar } from "./zip.mjs";

const RAIZ = resolve(dirname(fileURLToPath(import.meta.url)), "..");
/** Campos preenchidos no teste de fumaça (valores falsos; nenhuma chamada externa no tools/list). */
const CAMPOS = { banco: join(tmpdir(), "mcpb-teste-messages.db") };

function resolverUv() {
  if (process.env.UV_BIN) return process.env.UV_BIN;
  const bin = process.platform === "win32" ? "uv.exe" : "uv";
  const sep = process.platform === "win32" ? ";" : ":";
  const candidatos = [
    join(homedir(), ".local", "bin", bin),
    join(homedir(), ".cargo", "bin", bin),
    "/usr/local/bin/uv",
    "/usr/bin/uv",
    "/opt/homebrew/bin/uv",
    ...(process.env.PATH ?? "")
      .split(sep)
      .filter(Boolean)
      .map((dir) => join(dir, bin)),
  ];
  const encontrado = candidatos.find((c) => existsSync(c));
  if (!encontrado) {
    throw new Error("Executável uv não encontrado; instale o uv, garanta que está no PATH ou defina UV_BIN.");
  }
  return encontrado;
}

function extrairPins(requisitos) {
  const pins = [];
  for (const bruta of requisitos.split(/\r?\n/u)) {
    let linha = bruta.trim();
    if (!linha || linha.startsWith("#") || linha.startsWith("--hash=")) continue;
    if (linha.endsWith("\\")) linha = linha.slice(0, -1).trim();
    const idxHash = linha.indexOf("--hash=");
    if (idxHash !== -1) linha = linha.slice(0, idxHash).trim();
    if (!linha.includes("==")) continue;
    const [pinParte, marcadorParte] = linha.split(";");
    const pin = pinParte.trim();
    const marcador = marcadorParte?.trim();
    pins.push(marcador ? `${pin} ; ${marcador}` : pin);
  }
  return pins;
}

/** pyproject.toml com as versões exatas do requirements.txt e uv.lock conferido contra os hashes dele. */
function servidorPython(pasta, saida) {
  const mcp = join(pasta, "mcp");
  const server = join(saida, "server");
  const modulos = readdirSync(mcp)
    .filter((f) => f.endsWith(".py"))
    .sort((a, b) => a.localeCompare(b)); // a ordem do readdir depende do sistema de arquivos e mudaria o zip
  for (const f of modulos) copyFileSync(join(mcp, f), join(server, f));
  copyFileSync(join(pasta, "extensao/iniciar.py"), join(server, "iniciar.py"));

  const requisitos = readFileSync(join(mcp, "requirements.txt"), "utf8");
  const pins = extrairPins(requisitos);
  writeFileSync(
    join(server, "pyproject.toml"),
    '[project]\nname = "whatsapp-mcp"\nversion = "0"\nrequires-python = ">=3.13"\ndependencies = [\n' +
      pins.map((p) => `  ${JSON.stringify(p)},\n`).join("") +
      "]\n\n[tool.uv]\npackage = false\n",
  );
  execFileSync(resolverUv(), ["lock", "--quiet", "--directory", server], {
    stdio: ["ignore", "inherit", "inherit"],
  });

  const permitidos = new Set(requisitos.match(/sha256:[0-9a-f]{64}/gu));
  const estranhos = (readFileSync(join(server, "uv.lock"), "utf8").match(/sha256:[0-9a-f]{64}/gu) ?? []).filter(
    (h) => !permitidos.has(h),
  );
  if (estranhos.length > 0) throw new Error(`uv.lock tem ${estranhos.length} hash(es) fora de mcp/requirements.txt.`);
  return [...modulos, "iniciar.py", "pyproject.toml", "uv.lock"].map((f) => `server/${f}`);
}

async function testarFumaca(manifesto, saida) {
  const { command, args, env } = manifesto.server.mcp_config;
  const campos = CAMPOS;
  const ambiente = { PATH: process.env.PATH ?? "" };
  for (const v of ["HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "SystemRoot", "UV_CACHE_DIR"]) {
    if (process.env[v]) ambiente[v] = process.env[v];
  }
  for (const [variavel, valor] of Object.entries(env)) {
    ambiente[variavel] = valor.replace(/\$\{user_config\.(\w+)\}/gu, (marca, chave) => campos[chave] ?? marca);
  }
  const client = new Client({ name: "teste-mcpb", version: "0" });
  await client.connect(
    new StdioClientTransport({
      command: command === "node" ? process.execPath : command,
      args: args.map((a) => a.replaceAll("${__dirname}", saida)),
      env: ambiente,
      stderr: "inherit",
    }),
  );
  const { tools } = await client.listTools();
  await client.close();
  if (tools.length === 0) throw new Error("O servidor empacotado não listou ferramentas.");
  return tools.length;
}

async function empacotar() {
  const pasta = RAIZ;
  const manifesto = JSON.parse(readFileSync(join(pasta, "manifest.json"), "utf8"));
  const version = readFileSync(join(pasta, "version.txt"), "utf8").trim();
  if (manifesto.version !== version)
    throw new Error(`manifest.json (${manifesto.version}) ≠ version.txt (${version}).`);

  const saida = join(RAIZ, "dist-mcpb", "whatsapp");
  rmSync(saida, { recursive: true, force: true });
  mkdirSync(join(saida, "server"), { recursive: true });
  const arquivosServidor = servidorPython(pasta, saida);

  const arquivo = join(RAIZ, "dist-mcpb", `whatsapp-${version}.mcpb`);
  const conteudo = {
    "manifest.json": readFileSync(join(pasta, "manifest.json")),
    LICENSE: readFileSync(join(RAIZ, "LICENSE")),
  };
  // Ícone da extensão (manifest.icon): só um PNG na pasta do manifesto, sem subpastas.
  if (manifesto.icon !== undefined) {
    if (!/^[\w-]+\.png$/u.test(manifesto.icon)) throw new Error(`manifest.icon inválido: ${manifesto.icon}`);
    conteudo[manifesto.icon] = readFileSync(join(pasta, manifesto.icon));
  }
  for (const f of arquivosServidor) conteudo[f] = readFileSync(join(saida, f));
  writeFileSync(arquivo, zipar(conteudo));

  const ferramentas = await testarFumaca(manifesto, saida);
  console.error(`${arquivo} (${ferramentas} ferramentas)`);
}

await empacotar();
