---
title: "Testes junto do código"
description: "Confere que código novo ou corrigido chega com teste automatizado."
when: "PRs que mudam código-fonte, fora os que mudam só documentação ou configuração"
actions: "Comentar na linha que descumpre; não alterar código, rótulos, revisores, aprovação nem merge"
type: check
---

## O que conferir

- Toda funcionalidade nova vem com testes automatizados no mesmo PR.
- Toda correção de bug vem com um teste que falha sem a correção.
- Todo campo sensível novo tem teste de máscara e caso nas fixtures de segurança.
- Teste não é desativado, pulado nem enfraquecido para o CI passar.
- Sem teste para código novo, o PR precisa justificar por quê.

Fonte: `CONTRIBUTING.md` (Política de testes).
