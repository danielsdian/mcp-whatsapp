## Resumo

Descreva a mudança e cite a issue relacionada (ex.: `Closes #12`).

## Tipo de mudança

- [ ] Correção de bug
- [ ] Nova ferramenta ou fonte de dados
- [ ] Melhoria na máscara de dados ou na segurança
- [ ] Documentação
- [ ] CI, dependências ou Docker

## Servidor afetado

- [ ] `superlogica-erp` (`connectors/superlogica-erp/src/`)
- [ ] `google-contatos` (`connectors/google-contatos/src/`)
- [ ] `whatsapp` (`connectors/whatsapp/`)
- [ ] Núcleo compartilhado (`packages/core/src/`)
- [ ] Outra

## Checklist

- [ ] `npm run typecheck && npm test && npm run build` passa localmente.
- [ ] Todos os commits têm sign-off (`git commit -s`) e os arquivos novos têm o cabeçalho SPDX.
- [ ] Leitura só por GET e escrita só com rotas fixas, prévia, confirmação e auditoria; nenhuma URL ou rota vinda do modelo.
- [ ] Campos sensíveis novos são mascarados e têm teste.
- [ ] Nenhum token, dado pessoal real ou dado de um ambiente específico (domínio, caminho, nome) foi incluído.
- [ ] O título do PR segue Conventional Commits (`feat(erp): ...`, `fix(whatsapp): ...`): ele gera a versão e o CHANGELOG.
- [ ] README, `.env.example` e `DOCKER.md` foram atualizados, quando aplicável.
