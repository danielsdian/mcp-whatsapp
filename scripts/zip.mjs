// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
/** Zip mínimo (deflate, sem dependências) para os pacotes .mcpb. Datas fixas: o mesmo código gera o mesmo arquivo. */

import { crc32, deflateRawSync } from "node:zlib";

const DATA_DOS = 0; // 00:00:00
const DIA_DOS = ((2026 - 1980) << 9) | (1 << 5) | 1; // 01/01/2026

/** @param {Record<string, Buffer>} arquivos caminho no zip → conteúdo */
export function zipar(arquivos) {
  const locais = [];
  const centrais = [];
  let deslocamento = 0;
  for (const [caminho, conteudo] of Object.entries(arquivos)) {
    const nome = Buffer.from(caminho, "utf8");
    const comprimido = deflateRawSync(conteudo, { level: 9 });
    const crc = crc32(conteudo);
    const comum = (b, o) => {
      b.writeUInt16LE(20, o); // versão necessária
      b.writeUInt16LE(0x0800, o + 2); // nomes em UTF-8
      b.writeUInt16LE(8, o + 4); // deflate
      b.writeUInt16LE(DATA_DOS, o + 6);
      b.writeUInt16LE(DIA_DOS, o + 8);
      b.writeUInt32LE(crc, o + 10);
      b.writeUInt32LE(comprimido.length, o + 14);
      b.writeUInt32LE(conteudo.length, o + 18);
      b.writeUInt16LE(nome.length, o + 22);
    };
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    comum(local, 4);
    locais.push(local, nome, comprimido);

    const central = Buffer.alloc(46);
    central.writeUInt32LE(0x02014b50, 0);
    central.writeUInt16LE((3 << 8) | 20, 4); // feito em Unix
    comum(central, 6);
    central.writeUInt32LE((0o100644 << 16) >>> 0, 38); // permissões rw-r--r--
    central.writeUInt32LE(deslocamento, 42);
    centrais.push(central, nome);
    deslocamento += local.length + nome.length + comprimido.length;
  }
  const diretorio = Buffer.concat(centrais);
  const fim = Buffer.alloc(22);
  fim.writeUInt32LE(0x06054b50, 0);
  fim.writeUInt16LE(Object.keys(arquivos).length, 8);
  fim.writeUInt16LE(Object.keys(arquivos).length, 10);
  fim.writeUInt32LE(diretorio.length, 12);
  fim.writeUInt32LE(deslocamento, 16);
  return Buffer.concat([...locais, diretorio, fim]);
}
