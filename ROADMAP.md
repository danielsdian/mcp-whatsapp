# Roadmap

Intenções para os próximos 12 meses (até dezembro de 2027). É uma declaração de intenção, não uma promessa. Sugestões são bem-vindas nas issues.

> **Proposta para revisão do mantenedor.** Este roadmap foi montado a partir do código e do estado do projeto em 22/12/2026. Os itens marcados *(proposta)* só valem como intenção depois que o mantenedor os confirmar.

## Metas para 12 meses

| Meta | Indicador | Situação (22/12/2026) |
| :---- | :---- | :---- |
| Selo OpenSSF Best Practices *(proposta)* | [Projeto 18575](https://www.bestpractices.dev/projects/18575) | *Passing* conquistado; *Silver* em 96%; *Baseline* 2 exibido. *Gold* e *Baseline* 3 dependem de um segundo colaborador (abaixo) |
| OpenSSF Scorecard ≥ 8 *(proposta)* | Badge do README | Em andamento: o repositório foi criado em 22/12/2026, e as verificações Maintained e Code-Review dependem de tempo de existência e de revisores |
| SLSA Build Level 3 | Proveniência verificável (`gh attestation verify`) | ✅ Feito: a release v0.8.1 saiu com proveniência SLSA, SBOM, OpenVEX e `SHA256SUMS.txt` |

## Selos OpenSSF Best Practices: o que falta

Falta o que depende de um segundo colaborador no projeto:

- ***Gold*:** `bus_factor`, `contributors_unassociated` e `two_person_review`.
- ***Baseline* 3:** OSPS-QA-07.01 (aprovação das mudanças por outra pessoa).

## Meta: atrair um segundo colaborador *(proposta)*

Ter pelo menos uma pessoa de fora, ativa e com vínculo próprio, que contribua e revise PRs: manter issues [`good first issue`](https://github.com/danielsdian/mcp-whatsapp/labels/good%20first%20issue) abertas e divulgar o conector em comunidades de MCP e de imobiliárias. A pessoa de confiança do arranjo de continuidade não conta para o *bus factor* (veja o [GOVERNANCE.md](GOVERNANCE.md#continuidade)).

## Planejado

- *(proposta)* **Núcleo de garantias em Python e Go:** manter a máscara e os casos de `test-utils/fixtures-seguranca.json` em dia com o núcleo TypeScript (`@danielsdian/mcp-core`).
- *(proposta)* **Compatibilidade com outras IAs:** validar e documentar o uso do conector em clientes MCP além do Claude (como o Gemini CLI), via stdio e Streamable HTTP com OAuth 2.1, mantendo a máscara LGPD.
- *(proposta)* **Qualidade das definições:** manter a avaliação TDQS no CI (`tdqs.yml`) e revisar as descrições das ferramentas quando a nota cair.

## Já entregue

- Repositório próprio desde 22/12/2026, com histórico, releases e garantias trazidos do monorepo ([ADR 0006](docs/adr/0006-cisao-do-monorepo.md)).
- Ponte Go (aparelho conectado, sem envio) e servidor MCP em Python somente leitura, com transcrição opcional de áudios e fuzzing da ponte (ClusterFuzzLite).
- Testes de cobertura mínima no CI (90% de instruções e 80% de ramos), build repetível do `.mcpb` e releases com proveniência SLSA.

## Fora do escopo

- Armazenar, sincronizar ou fazer cache dos dados da fonte além do banco local da ponte, que é o próprio objeto do conector.
- Rotas genéricas ("chame qualquer endpoint") ou ferramentas que recebam URL do modelo.
