// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

import { describe, expect, it } from "vitest";
import {
  ambienteFilho,
  CONECTORES,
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
  resumirResultado,
  TDQS_SITE,
  validarRecorte,
} from "../lib/tdqs.mjs";

const TS = "2026-12-21T10:00:00.000Z";
const CHAVE = "tdqs_abcdef1234567890";

// Fixtures locais no formato de schemas/score-report.json e schemas/lint-report.json do mcp-tdqs.
function score({ nota = 4.1, tier = "A", tools = [] } = {}) {
  return {
    generatedAt: TS,
    model: "modelo-fixture",
    specVersion: "1.3",
    server: { name: "superlogica-erp", toolCount: tools.length },
    serverScore: { overallScore: nota, overallTier: tier },
    tools: tools.map(([name, tdqs, t = "A"]) => ({ name, tdqs, tier: t })),
  };
}

function resultado({ conector = "superlogica-erp", modo = "read-only", total = 3, sc = score(), lint, falha } = {}) {
  return {
    metadados: montarMetadados({ conector, modo, totalFerramentas: total, timestamp: TS, versaoTdqs: "0.2.0" }),
    urlRelatorio: null,
    falha: falha ?? null,
    lint: lint ?? { findings: [] },
    score: sc,
  };
}

describe("lerArgumentos", () => {
  it("mantém o padrão antigo sem --tdqs", () => {
    expect(lerArgumentos([])).toEqual({
      conector: "todos",
      comEscrita: false,
      relatorio: false,
      arquivoSaida: null,
      tdqs: false,
      comparar: null,
      ignoradas: [],
    });
  });

  it("aceita conector, arquivo de saída e as opções antigas", () => {
    const a = lerArgumentos(["whatsapp", "saida.md", "--com-escrita", "--relatorio"]);
    expect(a).toMatchObject({ conector: "whatsapp", arquivoSaida: "saida.md", comEscrita: true, relatorio: true });
  });

  it("lê --tdqs e --tdqs-comparar sem confundir o arquivo com a saída", () => {
    const a = lerArgumentos(["google-contatos", "--tdqs", "--tdqs-comparar=.tdqs/antes.json"]);
    expect(a).toMatchObject({
      conector: "google-contatos",
      tdqs: true,
      comparar: ".tdqs/antes.json",
      arquivoSaida: null,
    });
  });

  it("recusa --tdqs-comparar sem --tdqs ou sem .json", () => {
    expect(() => lerArgumentos(["--tdqs-comparar=a.json"])).toThrow(ErroUso);
    expect(() => lerArgumentos(["--tdqs", "--tdqs-comparar=a.txt"])).toThrow(/\.json/u);
  });

  it("só avisa sobre opção desconhecida, como antes", () => {
    expect(lerArgumentos(["--foo"]).ignoradas).toEqual(["--foo"]);
  });
});

describe("validarRecorte", () => {
  it("expande todos e define o modo", () => {
    expect(validarRecorte({ conector: "todos", comEscrita: false })).toEqual({
      conectores: [...CONECTORES],
      modo: "read-only",
    });
    expect(validarRecorte({ conector: "whatsapp", comEscrita: true })).toEqual({
      conectores: ["whatsapp"],
      modo: "com-escrita",
    });
  });

  it("recusa conector desconhecido e comparação em todos", () => {
    expect(() => validarRecorte({ conector: "superlogica-erp", comEscrita: false })).toThrow(/Conector inválido/u);
    expect(() => validarRecorte({ conector: "todos", comEscrita: false, comparar: "a.json" })).toThrow(ErroUso);
  });
});

describe("montarArgumentosTdqs", () => {
  const base = {
    binario: "/x/bin/tdqs.js",
    arquivoTools: "/t/a b.json",
    nomeServidor: "erp",
    arquivoSaida: "/t/o.json",
  };

  it("monta o score hospedado em array, com o site fixo e sem a chave", () => {
    const args = montarArgumentosTdqs({ ...base, comando: "score" });
    expect(args).toEqual([
      "/x/bin/tdqs.js",
      "score",
      "--file",
      "/t/a b.json",
      "--server-name",
      "erp",
      "--format",
      "json",
      "--output",
      "/t/o.json",
      "--hosted",
      TDQS_SITE,
    ]);
    expect(args.join(" ")).not.toMatch(/api-key|tdqs_/u);
  });

  it("monta o lint local sem rede e sem limiar", () => {
    const args = montarArgumentosTdqs({ ...base, comando: "lint" });
    expect(args.slice(0, 2)).toEqual(["/x/bin/tdqs.js", "lint"]);
    expect(args).toContain("never");
    expect(args).not.toContain("--hosted");
  });

  it("recusa outro comando", () => {
    expect(() => montarArgumentosTdqs({ ...base, comando: "rm" })).toThrow(ErroUso);
  });
});

describe("ambienteFilho", () => {
  const env = {
    PATH: "/bin",
    HOME: "/h",
    TDQS_API_KEY: CHAVE,
    TDQS_BASE_URL: "https://outro.exemplo",
    GITHUB_TOKEN: "ghs_segredo",
  };

  it("repassa só o necessário e a chave apenas ao score", () => {
    expect(ambienteFilho(env, { comChave: true })).toEqual({ PATH: "/bin", HOME: "/h", TDQS_API_KEY: CHAVE });
    expect(ambienteFilho(env, { comChave: false })).toEqual({ PATH: "/bin", HOME: "/h" });
  });
});

describe("redigir", () => {
  it("remove a chave, tokens tdqs_ e cabeçalhos de autorização", () => {
    const texto = `falhou com ${CHAVE} Authorization: Bearer xyz.123 e chave tdqs_outra`;
    const limpo = redigir(texto, CHAVE);
    expect(limpo).not.toContain(CHAVE);
    expect(limpo).not.toContain("xyz.123");
    expect(limpo).not.toContain("tdqs_outra");
  });
});

describe("classificarFalha", () => {
  const recusa = (status) => `The hosted API refused the report: ${status}: {"error":"x"}\n`;

  it("devolve null quando deu certo", () => {
    expect(classificarFalha({ codigo: 0, stderr: "hosted report: completed\n" })).toBeNull();
  });

  it.each([
    [recusa("401 Unauthorized"), "auth"],
    [recusa("403 Forbidden"), "auth"],
    [recusa("429 Too Many Requests"), "cota"],
    [recusa("503 Service Unavailable"), "servidor"],
    ["fetch failed\n", "rede"],
    ["getaddrinfo ENOTFOUND tdqs.dev\n", "rede"],
    ["--hosted needs that site's API key as --api-key or TDQS_API_KEY\n", "auth"],
    ["The hosted report abc did not finish within 600000 ms\n", "timeout"],
    ["algo inesperado\n", "desconhecido"],
  ])("classifica %j como %s", (stderr, tipo) => {
    expect(classificarFalha({ codigo: 2, stderr }).tipo).toBe(tipo);
  });

  it("trata timeout deste script, limiar e ausência do binário", () => {
    expect(classificarFalha({ codigo: null, estourou: true }).tipo).toBe("timeout");
    expect(classificarFalha({ codigo: 1, stderr: "overall tier C is below the required B\n" }).tipo).toBe("limiar");
    expect(classificarFalha({ codigo: null, erro: Object.assign(new Error("spawn"), { code: "ENOENT" }) }).tipo).toBe(
      "ambiente",
    );
  });

  it("nunca devolve a chave e corta o detalhe", () => {
    const f = classificarFalha({
      codigo: 2,
      stderr: `hosted report: queued\nerro ${CHAVE} ${"x".repeat(400)}`,
      chave: CHAVE,
    });
    expect(f.detalhe).not.toContain(CHAVE);
    expect(f.detalhe.length).toBeLessThanOrEqual(301);
    expect(f.detalhe).not.toMatch(/^hosted report/u);
  });

  it("ignora avisos do Node no detalhe", () => {
    const stderr = "(node:12) [UNDICI-EHPA] Warning: experimental\n(Use `node --trace-warnings ...`)\nfetch failed\n";
    expect(classificarFalha({ codigo: 2, stderr })).toMatchObject({ tipo: "rede", detalhe: "fetch failed" });
  });
});

describe("extrairUrlRelatorio", () => {
  it("aceita só URL do tdqs.dev", () => {
    expect(extrairUrlRelatorio("hosted report: completed\nreport: https://tdqs.dev/reports/abc\n")).toBe(
      "https://tdqs.dev/reports/abc",
    );
    expect(extrairUrlRelatorio("report: https://malicioso.exemplo/x\n")).toBeNull();
    expect(extrairUrlRelatorio("report: não-é-url\n")).toBeNull();
    expect(extrairUrlRelatorio("")).toBeNull();
  });
});

describe("nomeBase e metadados", () => {
  it("gera nome válido no Windows e metadados explícitos do recorte", () => {
    expect(nomeBase({ conector: "whatsapp", modo: "read-only", timestamp: TS })).toBe(
      "whatsapp-read-only-2026-12-21T10-00-00-000Z",
    );
    expect(
      montarMetadados({
        conector: "whatsapp",
        modo: "read-only",
        totalFerramentas: 9,
        timestamp: TS,
        versaoTdqs: "0.2.0",
      }),
    ).toEqual({
      conector: "whatsapp",
      modo: "read-only",
      totalFerramentas: 9,
      timestamp: TS,
      versaoTdqs: "0.2.0",
      site: TDQS_SITE,
    });
  });
});

describe("resumo", () => {
  it("resume nota, lint e as três piores ferramentas", () => {
    const r = resultado({
      sc: score({
        tools: [
          ["a", 4.5],
          ["b", 3.2, "C"],
          ["c", 3.9, "B"],
          ["d", 4.0, "B"],
        ],
      }),
      lint: { findings: [{ severity: "error" }, { severity: "warning" }, { severity: "warning" }] },
    });
    const resumo = resumirResultado(r);
    expect(resumo).toMatchObject({ tier: "A", nota: 4.1, lint: { erros: 1, avisos: 2, notas: 0 } });
    expect(resumo.piores.map((p) => p.nome)).toEqual(["b", "c", "d"]);
  });

  it("gera Markdown com falhas, escape de tabela e comparação", () => {
    const md = gerarResumoMarkdown({
      timestamp: TS,
      versaoTdqs: "0.2.0",
      resultados: [
        resultado({ sc: score({ tools: [["x|y", 3.0, "C"]] }) }),
        resultado({ conector: "whatsapp", sc: null, lint: null, falha: { tipo: "cota", mensagem: "cota diária" } }),
      ],
      comparacao: { notaAnterior: 4.0, notaAtual: 4.1, delta: 0.1, tierAnterior: "B", tierAtual: "A", ferramentas: [] },
    });
    expect(md).toContain("| `superlogica-erp` | read-only | 3 | A 4.1 | 0/0 | ok |");
    expect(md).toContain("falhou: cota diária");
    expect(md).toContain("x\\|y");
    expect(md).toContain("B 4.0 → A 4.1 (+0.1)");
    expect(md).toContain("nenhuma mudou de nota");
  });
});

describe("compararResultados", () => {
  it("compara o mesmo recorte e lista só o que mudou", () => {
    const antes = resultado({
      sc: score({
        nota: 4.0,
        tier: "B",
        tools: [
          ["a", 4.0],
          ["b", 3.0],
          ["c", 4.0],
        ],
      }),
    });
    const depois = resultado({
      sc: score({
        nota: 4.1,
        tools: [
          ["a", 4.0],
          ["b", 3.5],
          ["d", 4.2],
        ],
      }),
    });
    const c = compararResultados(antes, depois);
    expect(c).toMatchObject({ notaAnterior: 4.0, notaAtual: 4.1, delta: 0.1, tierAnterior: "B", tierAtual: "A" });
    expect(c.ferramentas).toEqual([
      { nome: "b", antes: 3.0, depois: 3.5 },
      { nome: "c", antes: 4.0, depois: null },
      { nome: "d", antes: null, depois: 4.2 },
    ]);
  });

  it("recusa recortes diferentes e arquivos sem nota ou metadados", () => {
    expect(() => compararResultados(resultado({ total: 33 }), resultado({ total: 77 }))).toThrow(/totalFerramentas/u);
    expect(() => compararResultados(resultado({ modo: "com-escrita" }), resultado())).toThrow(/modo/u);
    expect(() => compararResultados(resultado({ sc: null }), resultado())).toThrow(ErroUso);
    expect(() => compararResultados({}, resultado())).toThrow(/metadados/u);
  });
});

describe("codigoSaida", () => {
  it("é diferente de zero quando algum conector falhou", () => {
    expect(codigoSaida([resultado(), resultado()])).toBe(0);
    expect(codigoSaida([resultado(), resultado({ falha: { tipo: "rede", mensagem: "x" } })])).toBe(1);
  });
});

describe("gerarDetalhesMarkdown", () => {
  it("lista as piores com notas, justificativas abaixo de 4, lint e coerência", () => {
    const sc = score({
      tools: [
        ["boa", 4.8],
        ["fraca", 2.9, "D"],
      ],
    });
    sc.serverScore.coherenceSummary = "Nomes   consistentes.";
    sc.serverScore.shadowingRisks = [{ tool: "a", cheaperSibling: "b", justification: "fazem o mesmo" }];
    sc.tools[1].scores = { purpose_clarity: 4, usage_guidelines: 2 };
    sc.tools[1].flags = ["vague"];
    sc.tools[1].justifications = {
      purpose_clarity: { score: 4, justification: "clara" },
      usage_guidelines: { score: 2, justification: "não diz quando usar" },
    };
    const lint = {
      findings: [
        { tool: "fraca", severity: "warning", rule: "no-output-schema" },
        { tool: null, severity: "info", rule: "x" },
      ],
    };
    const md = gerarDetalhesMarkdown([resultado({ sc, lint }), resultado({ conector: "whatsapp", sc: null })], {
      piores: 1,
    });
    expect(md).toContain("### superlogica-erp (read-only)");
    expect(md).toContain("- **Coerência:** Nomes consistentes.");
    expect(md).toContain("`a` x `b`: fazem o mesmo");
    expect(md).toContain("#### `fraca` D 2.9");
    expect(md).toContain("- **Notas:** purpose 4, usage 2");
    expect(md).toContain("- **Sinais:** vague");
    expect(md).toContain("- **Lint:** warning no-output-schema");
    expect(md).toContain("- **usage_guidelines (2):** não diz quando usar");
    expect(md).not.toContain("purpose_clarity (4)");
    expect(md).not.toContain("`boa`");
    expect(md).not.toContain("whatsapp");
  });
});
