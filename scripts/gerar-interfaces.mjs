// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
/**
 * Gera docs/INTERFACES.md, a referência das interfaces externas: ferramentas MCP (funções
 * públicas dos módulos mcp/ferramentas_*.py), rotas HTTP e variáveis de ambiente (de .env.example).
 *
 *   node scripts/gerar-interfaces.mjs            # regrava o arquivo
 *   node scripts/gerar-interfaces.mjs --conferir # falha se o arquivo estiver desatualizado
 */

import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { delimiter, dirname, isAbsolute, join } from "node:path";
import { fileURLToPath } from "node:url";

const RAIZ = join(dirname(fileURLToPath(import.meta.url)), "..");
const SAIDA = join(RAIZ, "docs/INTERFACES.md");

/**
 * Ferramentas do MCP Python: funções com o decorador @ferramenta(...) nos módulos ferramentas_*.py,
 * lidas pela AST do Python (parâmetro com valor padrão = opcional). Exige python3 num diretório absoluto do PATH.
 */
const LER_FERRAMENTAS = `
import ast, json, pathlib, sys
saida = []
def eh_ferramenta(no):
    return isinstance(no, ast.Call) and getattr(no.func, "id", "") in ("ferramenta", "ferramenta_com_imagens")
for arq in sorted(pathlib.Path(sys.argv[1]).glob("ferramentas_*.py")):
    arvore = ast.parse(arq.read_text(encoding="utf-8"))
    # Registro tardio: ferramenta(...)(funcao), como o de transcrever_audios.
    tardias = {c.args[0].id for c in ast.walk(arvore) if isinstance(c, ast.Call) and eh_ferramenta(c.func) and c.args and isinstance(c.args[0], ast.Name)}
    for no in arvore.body:
        if not isinstance(no, ast.FunctionDef):
            continue
        if no.name not in tardias and not any(eh_ferramenta(d) for d in no.decorator_list):
            continue
        args = no.args.args
        sem_padrao = len(args) - len(no.args.defaults)
        saida.append({"nome": no.name, "params": [a.arg + ("?" if i >= sem_padrao else "") for i, a in enumerate(args)]})
print(json.dumps(saida))
`;

/**
 * Caminho absoluto do python3, procurado só nas entradas absolutas do PATH: uma entrada relativa
 * (como "." ou vazia) deixaria um python3 do diretório atual ser executado no lugar (Sonar S4036).
 */
function localizarPython() {
  const nomes = process.platform === "win32" ? ["python3.exe", "python.exe"] : ["python3"];
  for (const dir of (process.env.PATH ?? "").split(delimiter)) {
    if (!isAbsolute(dir)) continue;
    for (const nome of nomes) {
      const caminho = join(dir, nome);
      if (existsSync(caminho)) return caminho;
    }
  }
  throw new Error("python3 não encontrado nas entradas absolutas do PATH");
}

function ferramentasWhatsapp() {
  const json = execFileSync(localizarPython(), ["-I", "-c", LER_FERRAMENTAS, join(RAIZ, "mcp")], { encoding: "utf8" });
  return JSON.parse(json)
    .map((t) => ({ ...t, escrita: false }))
    .sort((a, b) => a.nome.localeCompare(b.nome));
}

function variaveis() {
  const linhas = [];
  let grupo = "";
  for (const l of readFileSync(join(RAIZ, ".env.example"), "utf8").split("\n")) {
    const g = /^# --- ([^:(.]+)/u.exec(l);
    if (g) grupo = g[1].trim();
    const v = /^#? ?([A-Z][A-Z0-9_]+)=(.*)$/u.exec(l);
    if (v)
      linhas.push(`| \`${v[1]}\` | ${grupo} | ${l.startsWith("#") ? "não" : "sim"} | ${v[2] ? `\`${v[2]}\`` : "-"} |`);
  }
  return linhas;
}

const tabela = (tools) => [
  "| Ferramenta | Modo | Parâmetros (`?` = opcional) |",
  "| :---- | :---- | :---- |",
  ...tools.map(
    (t) =>
      `| \`${t.nome}\` | ${t.escrita ? "escrita" : "leitura"} | ${t.params.map((p) => `\`${p}\``).join(", ") || "-"} |`,
  ),
];

const conectores = { whatsapp: ferramentasWhatsapp() };
const md = [
  "# Interfaces externas",
  "",
  "<!-- Gerado por scripts/gerar-interfaces.mjs (npm run interfaces). Não edite à mão. -->",
  "",
  "Referência das interfaces do conector: ferramentas MCP, rotas HTTP e variáveis de ambiente.",
  "",
  "- **Saída:** CPF/CNPJ no texto das mensagens passam pela máscara LGPD (`mcp/mascara.py`); erros voltam com `isError`.",
  "- **Somente leitura:** nenhuma ferramenta envia mensagens; `preparar_resposta` devolve um link para o usuário enviar. `transcrever_audios` só existe com `WA_TRANSCRICAO_URL`, e `ver_midia`, com `WA_MIDIAS`.",
  "",
  "## Ferramentas MCP",
  "",
  ...Object.entries(conectores).flatMap(([nome, tools]) => [`### ${nome} (${tools.length})`, "", ...tabela(tools), ""]),
  "## Rotas HTTP",
  "",
  "| Rota | Método | Serviço | Uso |",
  "| :---- | :---- | :---- | :---- |",
  "| `/.well-known/oauth-protected-resource` | `GET` | MCP, com OAuth | Metadados do recurso protegido (RFC 9728) |",
  "| `/mcp` ou `/<WA_MCP_TOKEN>/mcp` | `POST` | MCP | MCP Streamable HTTP; `/mcp` só com OAuth |",
  "",
  "## Variáveis de ambiente",
  "",
  "Comentários e exemplos em [`.env.example`](../.env.example); detalhes no [README](../README.md).",
  "",
  "| Variável | Grupo | Obrigatória | Exemplo ou padrão |",
  "| :---- | :---- | :---- | :---- |",
  ...variaveis(),
  "",
].join("\n");

if (process.argv.includes("--conferir")) {
  if (readFileSync(SAIDA, "utf8") !== md) {
    console.error("docs/INTERFACES.md desatualizado: rode npm run interfaces.");
    process.exit(1);
  }
} else {
  writeFileSync(SAIDA, md);
  console.error(`docs/INTERFACES.md: ${Object.values(conectores).flat().length} ferramentas`);
}
