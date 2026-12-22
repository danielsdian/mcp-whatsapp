## Resumo

Descreva a mudança e cite a issue relacionada (ex.: `Closes #12`).

## Tipo de mudança

- [ ] Correção de bug
- [ ] Nova ferramenta ou fonte de dados
- [ ] Melhoria na máscara de dados ou na segurança
- [ ] Documentação
- [ ] CI, dependências ou Docker

## Parte afetada

- [ ] Ponte (bridge/, Go)
- [ ] MCP (mcp/, Python)
- [ ] Transcrição de áudios (whisper)
- [ ] Extensão .mcpb
- [ ] Outra

## Checklist

- [ ] `go test ./...` (em `bridge/`), `python -m pytest -q` (em `mcp/`) e `npm run lint:md` passam localmente.
- [ ] Todos os commits têm assinatura verificada e sign-off (`git commit -S -s`) e os arquivos novos têm o cabeçalho SPDX.
- [ ] Continua somente leitura: a ponte não envia mensagens, confirmação de leitura nem presença, e o MCP abre o banco só para leitura.
- [ ] Dados sensíveis novos são mascarados e têm teste.
- [ ] Nenhum token, dado pessoal real ou dado de um ambiente específico (domínio, caminho, nome) foi incluído.
- [ ] O título do PR segue Conventional Commits (`feat: ...`, `fix(mcp): ...`): ele gera a versão e o CHANGELOG.
- [ ] README, `.env.example` e `DOCKER.md` foram atualizados, quando aplicável.
