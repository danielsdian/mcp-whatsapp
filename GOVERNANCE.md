# Governança

O mcp-whatsapp é um projeto pequeno, com um único mantenedor. Este documento explica quem decide, como as decisões são tomadas e como o projeto continua se o mantenedor ficar indisponível.

## Papéis

| Papel | Quem | Responsabilidades |
| :---- | :---- | :---- |
| **Mantenedor** | [@danielsdian](https://github.com/danielsdian) | Define a direção, revisa e faz o merge das contribuições de fora e dos PRs de release (veja [`CODEOWNERS`](.github/CODEOWNERS); os PRs da própria conta e os minor e patch do Dependabot entram por [auto-merge](CONTRIBUTING.md#revisão)), faz a triagem de issues, trata relatos de segurança conforme a [SECURITY.md](SECURITY.md) e administra as configurações do repositório. |
| **Contribuidores** | Qualquer pessoa que abra uma issue ou PR | Seguem o [guia de contribuição](CONTRIBUTING.md) e o [código de conduta](CODE_OF_CONDUCT.md), e mantêm as verificações automáticas verdes. |
| **Assistentes de IA** | Claude Code, Copilot, Codex, Cursor, Gemini CLI | Trabalham sob direção humana e seguem o [`AGENTS.md`](AGENTS.md). As mudanças deles passam pelo mesmo PR e CI, e eles não fazem merge; um PR deles na conta do mantenedor que não seja rascunho entra por auto-merge quando as verificações passam. |

## Decisões

- O mantenedor toma a decisão final, depois de discutir na issue ou no PR.
- Mudanças chegam a `main` só por pull request com o CI verde.
- Mudanças grandes (fonte de dados nova, transporte novo, **qualquer forma de escrita**) começam por uma issue para combinar a abordagem.
- Divergências são resolvidas pelo mérito, sempre sob o código de conduta.

## Acesso a recursos sensíveis

Além dos secrets de release descritos abaixo, o envio da cobertura ao Codacy
usa o `CODACY_PROJECT_TOKEN` (ver [SECURITY.md](SECURITY.md)).

Credenciais (sessão do aparelho, segredo da URL, chave do serviço de transcrição) pertencem a quem implanta o servidor e nunca passam pelo repositório. Para o fluxo de release, o workflow `release.yml` usa a GitHub App dedicada (`RELEASE_PLEASE_CLIENT_ID` e `RELEASE_PLEASE_APP_PRIVATE_KEY`) para emitir tokens de curta duração e abrir/atualizar os PRs de release (com eles o CI roda no PR). O segredo `RELEASE_PLEASE_TOKEN` é mantido apenas nos fluxos que ainda dependem dele (como auto-merge); sem esses secrets, os workflows caem no `GITHUB_TOKEN`, que não dispara os workflows seguintes. O restante usa só o `GITHUB_TOKEN` efêmero de cada execução (login no GHCR) e a identidade OIDC do workflow (atestados Sigstore), sem chaves guardadas. Quem tem acesso a recursos sensíveis:

| Recurso | Quem tem acesso |
| :---- | :---- |
| Administração do repositório e secrets | [@danielsdian](https://github.com/danielsdian) (e, se o arranjo de continuidade for ativado, a pessoa de confiança descrita abaixo) |
| Merge na `main`, releases e publicação das imagens no GHCR | [@danielsdian](https://github.com/danielsdian) |
| Relatos privados de vulnerabilidade | [@danielsdian](https://github.com/danielsdian) |

### Permissões elevadas para novos colaboradores

Todo colaborador é **avaliado e aprovado pelo mantenedor antes** de receber permissão elevada: escrita no repositório, administração, acesso a secrets ou poder de publicar (merge, releases, imagens, pacotes). Enviar PRs, abrir issues e comentar não exigem permissão nem avaliação.

**Critérios de avaliação** (todos precisam ser atendidos; a lista é uma proposta e pode mudar por pull request):

1. **Histórico:** contribuições aceitas e de qualidade, em um período que mostre constância (referência: pelo menos 3 PRs mesclados em 60 dias), sem violações do [código de conduta](CODE_OF_CONDUCT.md).
2. **Identidade verificável:** conta do GitHub com identidade reconhecível e commits assinados (DCO).
3. **Conta protegida:** autenticação em dois fatores ativa; commits ou tags assinados quando o mantenedor pedir.
4. **Necessidade concreta:** uma tarefa que só se resolve com a permissão pedida (por exemplo, triagem de issues pede *Triage*; revisar e mesclar pede *Write*).
5. **Compreensão das regras:** leu e concorda com [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) e as regras invioláveis de [AGENTS.md](AGENTS.md) (leitura e escrita separadas, máscara LGPD, nenhum segredo).
6. **Menor privilégio:** a concessão começa pelo menor nível que atende à tarefa, vale por prazo definido (revisão a cada 6 meses) e é revogada quando a necessidade termina ou a conta fica inativa por mais de 6 meses.

**Processo:** a pessoa (ou quem a indica) pede em uma issue; o mantenedor confere os critérios na própria issue e decide; se aprovar, registra a concessão (pessoa, nível, data de revisão) neste documento por pull request e só então altera a permissão no GitHub. Acesso a secrets e administração nunca é concedido a quem não passou por todos os critérios, e o mantenedor pode revogar qualquer permissão a qualquer momento.

## Licença

O código é distribuído sob a [GNU AGPL-3.0](LICENSE). O mantenedor detém os direitos autorais do projeto e pode oferecer licenças comerciais em paralelo; para isso, contribuições relevantes podem exigir um CLA (veja o [guia de contribuição](CONTRIBUTING.md#licença-e-autoria-das-contribuições)). Mudar a licença é decisão do mantenedor.

## Continuidade

Todo o necessário para trabalhar no projeto está neste repositório, e o servidor não depende de nenhum serviço do mantenedor. Qualquer pessoa pode fazer um fork e continuar o trabalho com todo o histórico, nos termos da AGPL-3.0.

### Se o mantenedor ficar indisponível

**Arranjo de continuidade (registrado em 14/12/2026).** O mantenedor ([@danielsdian](https://github.com/danielsdian)) entregou a uma pessoa de confiança um envelope lacrado com os dados de acesso e de recuperação da conta do GitHub, instruções para a primeira semana e uma autorização assinada para administrar o projeto. A pessoa sabe quando abrir o envelope: falecimento, incapacidade, indisponibilidade sem contato ou pedido do mantenedor. Aberto o envelope, ela consegue, em até uma semana, criar e fechar issues, aceitar mudanças e publicar versões.

**O que essa pessoa não é.** Ela **não é um segundo mantenedor no dia a dia** e **não revisa PRs**: no funcionamento normal, o mantenedor continua decidindo, revisando e fazendo o merge de tudo, e a pessoa não tem papel na rotina do projeto. O arranjo só entra em ação nos casos acima.

**O que fica fora deste repositório.** Senhas, códigos de recuperação, o conteúdo detalhado do envelope e a localização dele **não** são registrados aqui nem em nenhum arquivo, issue ou PR do projeto.

**Revisão.** O arranjo é revisado a cada 12 meses (próxima revisão: dezembro de 2027); a revisão é registrada neste documento por pull request.

Independentemente do arranjo, qualquer pessoa pode fazer um fork e continuar o trabalho com todo o histórico, nos termos da AGPL-3.0, e as imagens e extensões já publicadas continuam disponíveis.

## Mudanças neste documento

Por pull request, aprovado pelo mantenedor.
