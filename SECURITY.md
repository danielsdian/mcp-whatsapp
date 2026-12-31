# Política de Segurança

Este conector lida com conversas de WhatsApp de imobiliárias (clientes, inquilinos, proprietários), então segurança e privacidade são tratadas como prioridade.

## Versões suportadas

| Versão | Suportada |
| ------ | --------- |
| Última release e `main` | :white_check_mark: |
| Versões anteriores | :x: |

Correções de segurança entram sempre em `main`, saem na próxima release e ficam no [CHANGELOG](CHANGELOG.md).

**Suporte e fim de vida (EOL):** só a última release `X.Y.Z` recebe correções; uma versão chega ao fim de vida no dia em que sai a seguinte (não há backport). Uma série maior (`X`) fica sem suporte assim que sai a próxima; a mudança é anunciada no CHANGELOG e nas notas da release. Imagens `nightly` são para teste, sem suporte. Para continuar recebendo correções, atualize para a última release.

## Como reportar uma vulnerabilidade

**Não** abra uma issue pública. Reporte em particular pelo canal privado do GitHub (*Private Vulnerability Reporting*): [avisos de segurança](https://github.com/danielsdian/mcp-whatsapp/security/advisories/new). Contato: o mantenedor, [@danielsdian](https://github.com/danielsdian). Relatos em português ou inglês.

Inclua, se possível: a versão ou commit, a ferramenta afetada, os passos para reproduzir e o impacto. **Nunca envie tokens reais nem dados pessoais**; use dados fictícios.

### O que esperar

- **Confirmação** do recebimento em até **72 horas**.
- **Avaliação** da reprodutibilidade e do impacto, com atualizações ao menos semanais.
- **Correção** por pull request em `main`, com crédito a quem reportou, se desejar.
- **Divulgação** em um aviso de segurança do GitHub e no CHANGELOG depois da correção.

## O que conta como vulnerabilidade

- Qualquer forma de o MCP **enviar** mensagens ou gravar na ponte: ele só lê o banco e prepara links para o usuário enviar.
- Qualquer forma de a ponte aceitar comandos de fora do contêiner além do que o [`AGENTS.md`](AGENTS.md) descreve, ou de chamar outro host além do WhatsApp e do serviço de transcrição configurado.
- **Vazamento** de tokens, da sessão do aparelho ou do segredo da URL em respostas, mensagens de erro ou logs.
- **Falhas na máscara** de CPF/CNPJ no texto das mensagens (`mcp/mascara.py`).
- Gravação de mensagens fora do volume local da ponte, ou retenção além do configurado.

O modelo de ameaças completo está no [caso de segurança](ASSURANCE_CASE.md).

## Prazos de correção

| Gravidade | Prazo |
| :---- | :---- |
| Crítica ou alta (CVSS ≥ 7.0) | Corrigida, ou documentada como não explorável, em **14 dias** |
| Média (CVSS 4.0 a 6.9) | Em **60 dias** |
| Baixa ou informativa (CVSS < 4.0) | Na próxima atualização de rotina |

Resumo: resposta inicial em até **72 horas** e toda falha com **CVSS ≥ 4.0** corrigida em até **60 dias**. Vale também para alertas do Dependabot nas dependências pip, Go e npm (scripts), nas GitHub Actions e nas imagens Docker.

## Análise de dependências (SCA) e código (SAST)

| Ferramenta | Quando | Política |
| :---- | :---- | :---- |
| Dependabot (npm, pip, Go, Actions, Docker) | Semanal e por alerta | Atualizações seguem os prazos acima |
| `dependency-review.yml` | Todo PR | Bloqueia dependência nova com vulnerabilidade moderada ou maior |
| CodeQL (*code scanning*; Python, Go, JavaScript dos scripts e Actions; `codeql.yml`, sem filtro de caminho) | Todo PR, push e semanal | **Bloqueia o merge** (ruleset da `main`) de PR que introduza alerta de segurança de gravidade média (CVSS ≥ 4.0) ou maior, ou qualquer alerta de nível erro; os demais seguem os prazos acima |
| Socket Security (`socket.yml`) | Todo PR e push | Analisa dependências e licenças das cadeias pip, Go e npm |
| OpenSSF Scorecard | Push e semanal | Alertas abertos são tratados nos prazos acima |
| Trivy (`docker.yml`, `whisper-imagem.yml` e `trivy.yml`) | Todo build de imagem; semanal nas imagens publicadas (`trivy.yml`) | Pacotes do sistema atualizados no build (`apt-get upgrade`, `apk upgrade`) ou, na base distroless do `whisper`, pelo digest (Dependabot); achados vão para o *code scanning* e seguem os prazos acima |
| zizmor (job de estilo do `ci.yml`) | Todo PR e push | Bloqueia o merge com achado nos workflows ou no `dependabot.yml`; exceções justificadas em `.github/zizmor.yml` |
| govulncheck (job da ponte no `ci.yml`) | Todo PR e push | Bloqueia o merge quando o código da ponte alcança uma vulnerabilidade conhecida (módulos ou biblioteca padrão) |

Antes de uma release: nenhum alerta de SCA ou SAST com CVSS ≥ 4.0 aberto sem correção ou justificativa registrada (falso positivo, não explorável ou sem correção do fornecedor, com data de revisão). Achados aceitos ficam no aviso de segurança ou no PR que os justifica.

## Vulnerabilidades que não afetam o projeto (VEX)

Quando um alerta (Dependabot, CodeQL, varredura das imagens) aponta uma vulnerabilidade em um componente que o projeto usa, mas que **não é explorável** aqui, o mantenedor registra a conclusão em um documento [OpenVEX](https://openvex.dev) (`.openvex.json`, na raiz), em vez de só fechar o alerta. O documento é anexado a cada release como `openvex.json`, entra no `SHA256SUMS.txt` e no atestado Sigstore.

**Processo:**

1. Quem analisa reúne a **evidência** (por exemplo: o código vulnerável não é importado, a função afetada nunca é chamada, a condição de ativação não existe na configuração) e a mostra no PR ou no aviso de segurança.
2. Só o **mantenedor** aprova. Nada é declarado `not_affected` sem a evidência registrada e sem essa aprovação.
3. O PR acrescenta uma declaração em `statements` com `vulnerability` (CVE ou GHSA), `products` (o pacote, em formato purl, ex.: `pkg:npm/exemplo@1.2.3`), `status` e, para `not_affected`, a `justification` (`component_not_present`, `vulnerable_code_not_present`, `vulnerable_code_not_in_execute_path`, `vulnerable_code_cannot_be_controlled_by_adversary` ou `inline_mitigations_already_exist`) e um `impact_statement` com a evidência. Outros status: `affected` (com `action_statement`), `fixed` e `under_investigation`.
4. A cada mudança, aumente `version` e atualize `timestamp`. A declaração é revisada quando o componente ou a versão muda e, no mais tardar, na data de revisão registrada no `impact_statement`.
5. Se a análise concluir que o projeto **é** afetado, o alerta segue os prazos de correção acima.

As declarações ativas ficam em [`.openvex.json`](.openvex.json); inicialmente ele é criado vazio (`"statements": []`) até que alguma vulnerabilidade seja formalmente declarada como não explorável.

## Segredos e credenciais

- **Onde ficam:** só em variáveis de ambiente de quem roda o servidor (configuração do Claude Desktop, `.env` com permissão `600` no servidor, ou secrets do orquestrador). Nunca em arquivos versionados, issues, PRs ou logs. O `.gitignore` ignora `.env`.
- **URL do conector remoto:** quando o conector roda num servidor com um segredo no caminho da URL, **a URL inteira é uma credencial**. Ela fica só nas configurações de conectores do Claude e no `.env` do servidor: nunca no repositório, em issues, PRs, capturas de tela, documentos ou projetos compartilhados. Se vazar, troque o segredo (veja o [README](README.md)).
- **Menor privilégio:** vincule um aparelho dedicado à imobiliária e não reaproveite a sessão da ponte em outro servidor.
- **Rotação:** troque o segredo da URL (`WA_MCP_TOKEN`) ao suspeitar de vazamento e quando alguém com acesso sair da equipe; desvincule o aparelho no WhatsApp se a sessão vazar.
- **Credenciais do projeto:** o workflow de release usa a GitHub App dedicada (`RELEASE_PLEASE_CLIENT_ID` e `RELEASE_PLEASE_APP_PRIVATE_KEY`) para emitir tokens de curta duração; o segredo `RELEASE_PLEASE_TOKEN` (*fine-grained*, só deste repositório, com validade de no máximo um ano) pode ser mantido apenas nos fluxos que ainda dependem dele. Publicação de imagens e atestados usa o `GITHUB_TOKEN` efêmero e OIDC (sem chaves guardadas). Só o mantenedor administra secrets.
- **Cobertura no Codacy:** o secret `CODACY_PROJECT_TOKEN` é o token de API
  deste repositório no Codacy. Ele dá acesso total ao repositório pela API v2
  do Codacy e vale no máximo um ano. O job de análise o usa só para enviar a
  cobertura; PRs de fork e do Dependabot não o recebem. Para trocar, gere outro
  no Codacy e grave com o mesmo nome.
- **Repositório:** ative o *secret scanning* com *push protection* nas configurações do GitHub.

## LGPD

A ponte guarda localmente a sessão do aparelho vinculado e as mensagens, num volume que só ela grava; o MCP só lê esse banco e mascara CPF/CNPJ antes de responder. Quem implanta o servidor continua sendo o controlador dos dados e deve avaliar o uso com o encarregado (DPO) da imobiliária, especialmente antes de expor o servidor pela internet. Se a transcrição usar um serviço externo (como OpenAI ou Groq), o áudio dos clientes sai do seu ambiente e exige base legal própria, como descrito no [caso de segurança](ASSURANCE_CASE.md#whatsapp).
