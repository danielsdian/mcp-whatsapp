# Caso de Segurança

Este documento explica por que o conector do WhatsApp é seguro para o uso a que se destina: dar ao Claude acesso de **leitura** às conversas de um número de WhatsApp de uma imobiliária, sem enviar mensagens e sem expor credenciais nem dados pessoais além do necessário.

Até a versão 0.8.0, o conector fazia parte do monorepo [mcp-superlogica-imobiliarias](https://github.com/danielsdian/mcp-superlogica-imobiliarias), cujo caso de segurança cobre as releases dessa época ([ADR 0006](docs/adr/0006-cisao-do-monorepo.md)).

## Arquitetura e fronteiras de confiança

| Ator ou peça | Confiança | O que pode fazer |
| :---- | :---- | :---- |
| WhatsApp (servidores) | Externo | Entrega as mensagens à ponte, que se vincula como aparelho conectado |
| Ponte (`bridge/`, Go) | Confiável, isolada | Só grava mensagens, contatos e (opcionalmente) áudios e transcrições no volume local; sem porta exposta |
| MCP (`mcp/`, Python) | Confiável | Só lê o banco (`mode=ro`, volume `:ro`, sessão escondida) e mascara CPF/CNPJ antes de responder |
| Serviço de transcrição | Escolhido por quem implanta | Recebe áudios só com `-transcricao` (ponte) ou `WA_TRANSCRICAO_URL` (MCP); de preferência o whisper local, em rede interna sem saída |
| Claude (cliente MCP) | Externo | Chama as ferramentas; o texto das mensagens é de terceiros e é tratado como dado |
| Proxy (Traefik) e provedor OAuth | Infraestrutura de quem implanta | TLS, OAuth 2.1 ou segredo no caminho, limite de chamadas |

## WhatsApp

O conector é escrito em Go (ponte) e Python (MCP) e não usa o núcleo TypeScript dos outros conectores, então implementa as mesmas garantias por conta própria. Ele difere deles em um ponto essencial: **guarda dados**.

| Argumento | Como vale no WhatsApp | Teste |
| :---- | :---- | :---- |
| Não há como escrever no sistema | A ponte não tem chamada de envio, leitura confirmada nem presença; o build da imagem falha se aparecer uma | `TestSemChamadasDeEnvio` (Go) e `grep` no `bridge/Dockerfile` |
| O MCP não altera dados | SQLite aberto com `mode=ro`, volume montado `:ro`, nenhuma ferramenta de envio (o servidor apenas prepara um link com o texto para envio manual pelo usuário) | `test_banco_aberto_somente_leitura`, `test_sem_ferramenta_de_envio` |
| Dados sensíveis mascarados | CPF e CNPJ no texto das mensagens, com dígito verificador para não esconder telefones (`mcp/mascara.py`, mesmas regras do `mask.ts` do núcleo TypeScript; os casos de `test-utils/fixtures-seguranca.json` valem para os dois) | `test_mascara.py`, `test_ferramentas_mascaram_documentos`, `test_fixtures_seguranca.py` |
| Entradas limitadas | Limites de linhas por ferramenta, no máximo 50 telefones por busca, datas e telefones validados; SQL sempre parametrizado | `test_data_invalida`, `test_busca_por_telefone_limites`, `test_telefone.py` |
| Conteúdo de terceiros não é instrução | As instruções do servidor dizem ao Claude para tratar as mensagens como dado | Revisão |
| Áudios só saem para o serviço escolhido | A ponte baixa as mensagens de voz só com `-audios N` e apaga os arquivos mais velhos que N dias; só com `-transcricao URL` ela os envia ao serviço e grava o texto na tabela `transcricoes`, que segue a retenção das mensagens. O MCP envia um áudio ao `WA_TRANSCRICAO_URL` só quando o Claude pede e ainda não há texto, sem guardá-lo. Toda transcrição passa pela máscara | `audios_test.go`, `transcricao_test.go`, `test_audios.py` |

**Riscos próprios:**

- **Armazenamento local.** A ponte guarda a sessão do aparelho vinculado (que dá acesso à conta) e as mensagens (até 24 meses com o `backup.sh`). O volume deve ter permissão restrita, backup cifrado ou em local confiável, e o MCP o monta só para leitura, com a pasta da sessão escondida.
- **Termos de Serviço.** O uso de um aparelho conectado não oficial viola os Termos do WhatsApp e pode levar ao banimento do número.
- **Transcrição.** O áudio vai para o serviço configurado em `-transcricao` (ponte) ou `WA_TRANSCRICAO_URL` (MCP), e o texto feito pela ponte fica guardado como as mensagens. Prefira um serviço na mesma máquina (whisper.cpp); com um serviço de terceiros (OpenAI, Groq), a voz dos clientes sai do seu ambiente, o que precisa de base legal na LGPD.
- **Modo local.** Em stdio, o MCP roda no computador e lê uma cópia local do banco; proteja essa pasta como o volume da VPS.
- **Exposição.** Prefira OAuth (`MCP_OAUTH_EMISSOR`, `mcp/oauth.py`, testado em `test_oauth.py`): JWT de chave assimétrica do provedor, emissor, audiência e validade conferidos, e só usuários da lista. Sem ele, o segredo do caminho chega ao contêiner; o log do servidor fica em `WARNING` para não gravá-lo, e o log de acesso do proxy deve ser desligado para essa rota. Restrinja a origem aos IPs da Anthropic. O `GET /healthz` (HEALTHCHECK) fica fora do segredo e do OAuth, mas só responde `ok`, sem ler o banco (`test_saude.py`).

## Conformidade SLSA Build Level 3

Os workflows [release.yml](.github/workflows/release.yml), [docker.yml](.github/workflows/docker.yml) e [whisper-imagem.yml](.github/workflows/whisper-imagem.yml) separam quem compila de quem assina. Os jobs de build rodam em runners GitHub efêmeros, com checkout sem persistência de credenciais e só `contents: read` (mais `packages: write` e `security-events: write` no build das imagens): sem `id-token: write` nem `attestations: write`, não conseguem emitir nem alterar proveniência. Eles entregam apenas os arquivos e os hashes; a proveniência SLSA v1 vem dos geradores oficiais e isolados do [slsa-github-generator](https://github.com/slsa-framework/slsa-github-generator), workflows reutilizáveis cuja identidade (workflow e tag) fica no certificado Sigstore:

| Artefato | Gerador | Proveniência |
| :---- | :---- | :---- |
| `.mcpb`, SBOMs, `openvex.json`, `SHA256SUMS.txt` e binários da ponte | `generator_generic_slsa3` | `<tag>.intoto.jsonl` na release |
| Imagens Docker | `generator_container_slsa3` | No registro, ligada ao digest |

A imagem `whisper` é a exceção: o [whisper.yml](.github/workflows/whisper.yml) chama o workflow reutilizável [whisper-imagem.yml](.github/workflows/whisper-imagem.yml), que compila sem `id-token` e atesta em outro job, com o atestado do GitHub (`actions/attest-build-provenance`).

Antes de anexar à release, o job `anexar-whatsapp` confere que os arquivos são exatamente os que o gerador assinou (`sha256sum -c` dos sujeitos) e só então emite, também fora do build, o atestado do GitHub (`actions/attest-build-provenance`, pacote em `<tag>.sigstore.json`). O build confere que a tag da release aponta para o commit do evento, que é o que a proveniência descreve. Os geradores são referenciados por tag (`@vX.Y.Z`), não por SHA, porque eles conferem a própria ref para emitir a identidade do builder; é a exceção que o OpenSSF Scorecard (Pinned-Dependencies) aceita. As demais Actions continuam fixadas por SHA completo.

Os artefatos não são mutáveis após a publicação da release; podem ser conferidos com:

```bash
slsa-verifier verify-artifact whatsapp-<versão>.mcpb \
  --provenance-path v<versão>.intoto.jsonl \
  --source-uri github.com/danielsdian/mcp-whatsapp --source-branch main
gh attestation verify whatsapp-<versão>.mcpb \
  --repo danielsdian/mcp-whatsapp \
  --signer-workflow danielsdian/mcp-whatsapp/.github/workflows/release.yml
```

As propriedades do nível 3 (build isolado e proveniência não adulterável pelo build) dependem ainda da integridade do GitHub Actions e do Sigstore, das regras de branch e da revisão humana da publicação. `mcp/tests/test_repositorio.py` confere que nenhum job de build recebe permissão de assinatura. Neste repositório (SHA-1, desde a [ADR 0006](docs/adr/0006-cisao-do-monorepo.md)), o `builder_go_slsa3` passou a ser viável para a ponte; a troca fica para um PR próprio, e até lá os binários seguem compilados no `mcpb-whatsapp` e cobertos pelo `generator_generic_slsa3`.

## Cadeia de suprimentos

Os lockfiles são versionados e conferidos pelo CI (`go.sum`, `mcp/requirements*.txt` com hashes, `package-lock.json` só das ferramentas de empacotamento); as GitHub Actions são fixadas por SHA completo (exceto os geradores SLSA, por tag); as imagens base, por digest. O Dependabot atualiza Go, pip, npm, Actions e Docker; a política [socket.yml](socket.yml) ignora apenas `dist`, `dist-mcpb`, `.venv` e `coverage`. O ClusterFuzzLite roda o fuzzer `FuzzDescribe` da ponte em todo PR que mexe nela.

## Riscos conhecidos

- **Nomes, telefones e o texto das mensagens continuam visíveis**, porque são necessários para o trabalho. Quem implanta decide se isso é adequado ao seu caso.
- **O modelo vê o que as ferramentas devolvem.** Mensagens são escritas por terceiros; o servidor não executa nada com base nelas, e o envio é sempre manual, pelo link de `preparar_resposta`.
- **No servidor remoto**, a segurança depende da camada na frente (TLS, OAuth ou segredo no caminho, limite de chamadas no proxy).

## Revisões

Registro da revisão humana de segurança: cada linha abaixo é revisada e aprovada pelo mantenedor ([@danielsdian](https://github.com/danielsdian)) no PR que a acrescenta; o PR aprovado é o registro. As revisões anteriores estão no caso de segurança do monorepo.

| Data | Escopo | Resultado |
| :---- | :---- | :---- |
| 2026-12-22 | Cisão: repositório próprio a partir da versão 0.8.0 do monorepo ([ADR 0006](docs/adr/0006-cisao-do-monorepo.md)) | Código e garantias inalterados; histórico convertido para SHA-1 sem as assinaturas antigas (as originais seguem verificáveis no monorepo); workflows, regras de arquitetura e documentação trazidos para o repositório |
| 2026-12-24 | Validações automáticas: govulncheck, zizmor e Trivy semanal; ponte passa a compilar com Go 1.27.5 | O CI e a release compilavam com Go 1.27.0, sem as correções de segurança das versões 1.27.x. govulncheck e zizmor rodam em jobs obrigatórios; `trivy.yml` varre as imagens publicadas. Pendente: restringir o token da App do release-please |
