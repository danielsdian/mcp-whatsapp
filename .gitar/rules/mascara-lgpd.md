---
title: "Máscara LGPD antes de logs e respostas"
description: "Confere que nenhum dado sensível chega ao modelo ou aos logs sem máscara."
when: "PRs que mudam mcp/, em especial respostas de ferramentas, logs ou máscara"
actions: "Comentar na linha que descumpre; não alterar código, rótulos, revisores, aprovação nem merge"
type: check
---

## O que conferir

- Toda resposta passa pela máscara de `mcp/mascara.py`, ligada por padrão; aponte o que a contorne.
- Campo sensível novo ganha teste em `mcp/tests/test_mascara.py` e caso em `test-utils/fixtures-seguranca.json`.
- Respostas, mensagens de erro e logs não levam token, sessão do aparelho nem segredo da URL.

Fonte: `AGENTS.md` (regra 2), `CONTRIBUTING.md` e `SECURITY.md`.
