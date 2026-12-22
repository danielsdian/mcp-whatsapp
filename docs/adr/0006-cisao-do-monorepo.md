# 0006. Cisão do monorepo em repositórios por conector

- **Status:** Aceita (PR de cutover [danielsdian/mcp-superlogica-imobiliarias#219](https://github.com/danielsdian/mcp-superlogica-imobiliarias/pull/219), mesclado em 22/12/2026)
- **Data:** 2026-12-22

## Contexto

Até dezembro de 2026, os conectores (`superlogica-erp`, `google-contatos`, `whatsapp` e `scaza`) e o núcleo TypeScript (`packages/core`) viviam no monorepo `danielsdian/mcp-superlogica-imobiliarias` (antes `mcp-imobiliarias`). Cada conector já tinha versão, imagem e extensão `.mcpb` próprias, mas um repositório só misturava públicos diferentes (quem usa só o WhatsApp recebia issues, alertas e releases dos outros) e impedia que cada conector aparecesse sozinho em catálogos como o Glama.

O monorepo usa objetos SHA-256. Os repositórios novos foram criados em SHA-1, o formato que o ecossistema de ferramentas de cadeia de suprimentos ainda espera (o `builder_go_slsa3`, por exemplo, não busca commits SHA-256).

## Decisão

1. `mcp-whatsapp`, `mcp-google-contatos` e `mcp-scaza` ganham repositórios próprios; o `superlogica-erp` e o núcleo ficam no repositório original, que passa a tratar só do Superlógica.
2. O histórico de cada conector é extraído com `git filter-repo` (só os caminhos do conector, movidos para a raiz) a partir de uma conversão fiel para SHA-1 (`git fast-export | git fast-import`): autoria, datas, mensagens e trailers `Signed-off-by` são preservados; as referências `(#N)` nas mensagens passam a apontar para o PR no monorepo (`danielsdian/mcp-superlogica-imobiliarias#N`).
3. As assinaturas GPG/SSH dos commits antigos não sobrevivem à reescrita (os hashes mudam). Os commits e tags originais, as releases, as proveniências SLSA e os atestados Sigstore continuam no monorepo, intactos, como trilha de auditoria; o DCO dos repositórios novos é conferido só a partir do commit de cutover.
4. As tags `<conector>-vX.Y.Z` não são recriadas nos repositórios novos. A primeira release de cada um sai com tag `vX.Y.Z`, continuando a numeração do conector.
5. O núcleo é publicado no npm como `@danielsdian/mcp-core`, com proveniência, a partir do repositório original. Os conectores Node o instalam por alias com o nome de hoje (`"@mcp-imobiliarias/core": "npm:@danielsdian/mcp-core@<versão exata>"`), então nenhum import muda. Versão exata, nunca intervalo ou `latest`; o Dependabot propõe as atualizações.
6. Cada repositório mantém os próprios workflows (CI, CodeQL, Scorecard, SonarQube Cloud, dependency review, imagens, release com SLSA Build Level 3), fixados por SHA. Não há workflow reutilizável central: o Scorecard com `publish_results`, os geradores SLSA e a confiança OIDC do SonarQube Cloud são configurados por repositório, e fixar um `workflow_call` central por SHA exigiria o mesmo número de atualizações.
7. As imagens passam a sair em `ghcr.io/danielsdian/<repositório>[/<peça>]`. As imagens antigas não são apagadas, para permitir voltar atrás.

## Consequências

- Cada repositório precisa de configuração própria no GitHub e nos serviços externos (rulesets, secrets da GitHub App do release-please, SonarQube Cloud, Socket, cadastro no OpenSSF Best Practices). O selo 18159 do OpenSSF continua sendo do repositório original.
- Os casos de teste de segurança (`test-utils/fixtures-seguranca.json`) passam a existir em cópias; quem mudar a máscara precisa atualizar as cópias juntas.
- Uma correção de segurança no núcleo exige release do núcleo e atualização da versão nos conectores Node.
