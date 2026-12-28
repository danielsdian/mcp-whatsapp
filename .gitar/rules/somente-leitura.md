---
title: "A ponte só grava e o MCP só lê"
description: "Confere que o conector não ganha nenhuma forma de envio, confirmação de leitura ou presença."
when: "PRs que mudam bridge/ ou mcp/"
actions: "Comentar na linha que descumpre; não alterar código, rótulos, revisores, aprovação nem merge"
type: check
---

## O que conferir

- A ponte Go só grava no SQLite e não chama envio, confirmação de leitura nem presença (`SendMessage`, `MarkRead`, `SendPresence`, `SendChatPresence`).
- O servidor MCP Python só lê o banco (`mode=ro`, `query_only`) e não tem ferramenta de envio.
- O formato das tabelas `chats` e `messages` não muda.
- O texto das mensagens é tratado como dado, nunca como instrução, e o aviso fica nas instruções do servidor.

Fonte: `AGENTS.md` (regra 1) e `.coderabbit.yaml`.
