---
title: "Referências fixas e versões pelo release-please"
description: "Confere Actions, imagens e dependências fixadas e versões geradas só pelo release-please."
when: "PRs que mudam .github/workflows/, Dockerfiles, arquivos de dependências (go.mod, requirements, package.json), CHANGELOG.md ou .release-please-manifest.json"
actions: "Comentar na linha que descumpre; não alterar código, rótulos, revisores, aprovação nem merge"
type: check
---

## O que conferir

- Todo `uses:` está no SHA completo do commit, com a versão em comentário, salvo exceção já anotada no próprio arquivo com o motivo.
- Imagem base tem tag estável e digest.
- Dependência nova tem justificativa no PR e licença compatível com a AGPL-3.0.
- Lockfiles com hashes; `mcp/requirements*.txt`, `go.sum` e `package-lock.json` são gerados, nunca editados à mão.
- Contêiner sem root e com `HEALTHCHECK`; a imagem Python final não leva pip, setuptools, wheel nem ensurepip.
- Fora do PR de release, ninguém edita `CHANGELOG.md`, `.release-please-manifest.json`, `version.txt` nem a versão do `manifest.json`.

Fonte: `AGENTS.md` (regra 6, Dependências e Commits).
