---
title: "Descrições de ferramentas no padrão TDQS"
description: "Confere descrições, parâmetros e documentação gerada das ferramentas MCP."
when: "PRs que criam ou alteram ferramentas, descrições ou esquemas em mcp/"
actions: "Comentar na linha que descumpre; não alterar código, rótulos, revisores, aprovação nem merge"
type: check
---

## O que conferir

- Descrição em português, detalhada: na dúvida, diga o que muda o uso em vez de cortar por tamanho. Cada frase traz informação útil: o que a ferramenta faz e devolve, quando usar e quando não usar (com o nome da ferramenta certa) e o que no comportamento muda o uso (paginação, cortes, erros, o que não grava). Sem repetir o que o esquema dos parâmetros ou as instruções do servidor já dizem (máscara, formato de data). Não há teto de frases nem de caracteres em teste; mantenha cada descrição abaixo de 2.000 caracteres e ponha o essencial primeiro.
- Parâmetros descritos em poucas palavras.
- Respostas enxutas por padrão, com paginação de padrão pequeno.
- Mudança de nome, modo ou parâmetro atualiza `docs/INTERFACES.md` (`node scripts/gerar-interfaces.mjs`). O texto da descrição não entra nesse arquivo.

Fonte: `AGENTS.md` (regra 5).
