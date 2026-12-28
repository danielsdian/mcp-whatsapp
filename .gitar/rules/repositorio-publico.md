---
title: "Sem segredos nem dados reais"
description: "Confere que nada de um ambiente real ou de um cliente entra no repositório público."
when: "Todo PR, incluindo testes, fixtures, documentação, título e descrição"
actions: "Comentar na linha que descumpre, sem repetir o dado encontrado; não alterar código, rótulos, revisores, aprovação nem merge"
type: check
---

## O que conferir

- Nenhum token, senha ou chave; credenciais só por variáveis de ambiente.
- Nenhuma URL de conector remoto, que é uma credencial.
- Nenhum dado real de cliente, inquilino ou proprietário em testes, fixtures, issues ou PRs.
- Nenhum domínio, IP, empresa, telefone, conta, caminho pessoal ou ID real; o domínio de exemplo é `mcp.exemplo.com.br`.
- Testes usam números fictícios e o CPF de teste indicado no `AGENTS.md`.

Ao comentar, indique o arquivo e a linha, sem copiar o valor para o comentário.

Fonte: `AGENTS.md` (Regras invioláveis).
