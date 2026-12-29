# 💬 Conector MCP: WhatsApp

<img src="docs/assets/icon.svg" alt="" width="96" align="right">

[![CI](https://github.com/danielsdian/mcp-whatsapp/actions/workflows/ci.yml/badge.svg)](https://github.com/danielsdian/mcp-whatsapp/actions/workflows/ci.yml)
[![CodeQL](https://github.com/danielsdian/mcp-whatsapp/actions/workflows/codeql.yml/badge.svg)](https://github.com/danielsdian/mcp-whatsapp/actions/workflows/codeql.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/danielsdian/mcp-whatsapp/badge)](https://scorecard.dev/viewer/?uri=github.com/danielsdian/mcp-whatsapp)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/18575/badge)](https://www.bestpractices.dev/projects/18575)
[![OpenSSF Baseline](https://www.bestpractices.dev/projects/18575/baseline)](https://www.bestpractices.dev/projects/18575/baseline-3)
[![Quality Gate](https://sonarcloud.io/api/project_badges/measure?project=danielsdian_mcp-whatsapp&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=danielsdian_mcp-whatsapp)
[![CodeFactor](https://www.codefactor.io/repository/github/danielsdian/mcp-whatsapp/badge)](https://www.codefactor.io/repository/github/danielsdian/mcp-whatsapp)
[![Codacy](https://app.codacy.com/project/badge/Grade/e0d43dfe08bc40eaaa5995d59b5a48a4)](https://app.codacy.com/gh/danielsdian/mcp-whatsapp/dashboard)
[![CodeRabbit](https://img.shields.io/coderabbit/prs/github/danielsdian/mcp-whatsapp?label=CodeRabbit+Reviews)](https://coderabbit.ai)
[![Glama](https://glama.ai/mcp/servers/danielsdian/mcp-whatsapp/badges/score.svg)](https://glama.ai/mcp/servers/danielsdian/mcp-whatsapp)
[![SLSA 3](https://slsa.dev/images/gh-badge-level3.svg)](https://slsa.dev)
[![Release](https://img.shields.io/github/v/release/danielsdian/mcp-whatsapp?label=release&color=blue)](https://github.com/danielsdian/mcp-whatsapp/releases)
[![Licença: AGPL-3.0](https://img.shields.io/badge/licen%C3%A7a-AGPL--3.0-blue)](LICENSE)

> Até a versão 0.8.0, este conector fazia parte do [mcp-superlogica-imobiliarias](https://github.com/danielsdian/mcp-superlogica-imobiliarias). Veja a [ADR 0006](docs/adr/0006-cisao-do-monorepo.md).

Dá ao Claude acesso **somente leitura** às conversas de um número de WhatsApp: listar conversas, ler uma conversa, buscar por termo, ver as mensagens recentes e, opcionalmente, transcrever mensagens de voz. Roda como servidor remoto ou, no Claude Desktop, no seu computador. Útil para achar o que um inquilino ou proprietário combinou, resumir o dia ou levantar pendências.

> **Família de conectores:** [mcp-superlogica-imobiliarias](https://github.com/danielsdian/mcp-superlogica-imobiliarias) (ERP Superlógica e núcleo `@danielsdian/mcp-core`) · [mcp-whatsapp](https://github.com/danielsdian/mcp-whatsapp) · [mcp-google-contatos](https://github.com/danielsdian/mcp-google-contatos) · [mcp-scaza](https://github.com/danielsdian/mcp-scaza). Com vários ligados, o próprio Claude cruza os dados entre eles.

São duas peças, uma dupla por número (conta):

| Peça | Linguagem | O que faz | Imagem |
| :---- | :---- | :---- | :---- |
| `bridge/` | Go ([whatsmeow](https://github.com/tulir/whatsmeow)) | Vincula-se ao número como **aparelho conectado** (como o WhatsApp Web) e só **grava** as mensagens num SQLite | `ghcr.io/danielsdian/mcp-whatsapp/bridge` |
| `mcp/` | Python ([SDK MCP](https://github.com/modelcontextprotocol/python-sdk)) | Servidor MCP (Streamable HTTP, ou stdio no modo local) que **lê** esse banco, aberto em modo somente leitura | `ghcr.io/danielsdian/mcp-whatsapp/mcp` |

> **Aviso:** o WhatsApp não tem API oficial para ler conversas de um número comum. A ponte usa o protocolo do WhatsApp Web, o que **viola os Termos de Serviço** e traz risco de **banimento do número**. Use por sua conta e risco, de preferência num número que você possa perder.

## 🌎 Overview (English)

**mcp-whatsapp** is a security-first, **read-only** [Model Context Protocol](https://modelcontextprotocol.io) server that lets Claude list, read and search the conversations of a WhatsApp number, linked as a companion device by a small Go bridge. It never sends messages: replies are drafted as `wa.me` links that a person reviews and sends. CPF/CNPJ in messages are masked for LGPD before reaching the model, and releases ship [SLSA Level 3](ASSURANCE_CASE.md#conformidade-slsa-build-level-3) provenance, SBOMs and reproducible `.mcpb` builds. The bridge uses the WhatsApp Web protocol, which violates WhatsApp's Terms of Service and may get the number banned.

**Quick start:** download `whatsapp-<version>.mcpb` and the bridge binary from [Releases](https://github.com/danielsdian/mcp-whatsapp/releases) ([local mode](#-modo-local-claude-desktop)), or run the Docker images ([DOCKER.md](DOCKER.md)). To build and test from source (Go and Python 3.13+):

```bash
git clone https://github.com/danielsdian/mcp-whatsapp.git && cd mcp-whatsapp
(cd bridge && go test ./...) && (cd mcp && pip install --require-hashes --no-deps -r requirements-dev.txt && python -m pytest -q)
```

**Get help and contribute:** report bugs or ideas in [Issues](https://github.com/danielsdian/mcp-whatsapp/issues), send changes via pull request ([CONTRIBUTING.md](CONTRIBUTING.md)), and report vulnerabilities privately ([SECURITY.md](SECURITY.md)). Issues and pull requests are welcome in **Portuguese or English**. Full interface reference: [docs/INTERFACES.md](docs/INTERFACES.md).

**Links rápidos:** [Instalação passo a passo](docs/INSTALACAO.md) · [Ferramentas](#-ferramentas) · [Segurança](#-segurança-e-lgpd) · [Ponte](#️-ponte-whatsapp-bridge) · [Conector MCP](#️-conector-mcp-whatsapp-mcp) · [Transcrição](#️-transcrição-de-áudios) · [Claude Desktop](#-modo-local-claude-desktop) · [Docker](DOCKER.md) · [Caso de segurança](ASSURANCE_CASE.md) · [Desenvolvimento](#-desenvolvimento) · [Contribuir](#-comunidade-segurança-e-contribuição)

---

## 🧰 Ferramentas

| Ferramenta | O que faz |
| :---- | :---- |
| `listar_conversas` | Conversas com nome, número em E.164, data da última mensagem e total, com busca por nome ou telefone |
| `listar_contatos` | Contatos com conversa 1:1, com o telefone em E.164 (`+5511900000001`) e no formato nacional, para cruzar em lote com o cadastro do ERP |
| `buscar_conversa_por_telefone` | Acha a conversa de até 50 telefones de uma vez, em qualquer formato (com ou sem DDI, DDD, zero, operadora ou nono dígito), opcionalmente com as últimas mensagens |
| `ler_conversa` | Uma conversa em ordem cronológica, com período opcional (`de`, `ate`) e limite de mensagens; o contato pode ser nome ou telefone em qualquer formato |
| `buscar_mensagens` | Mensagens que contêm um termo, opcionalmente de um contato e num período |
| `listar_mensagens_recentes` | Todas as mensagens das últimas N horas, de todas as conversas |
| `listar_conversas_sem_resposta` | Conversas em que a última mensagem é do contato: há quanto tempo a pessoa espera, quantas mensagens mandou e a última delas |
| `preparar_resposta` | Rascunho de resposta com um link `wa.me` que abre a conversa com o texto preenchido. **Não envia**: você revisa e aperta enviar |
| `transcrever_audios` | Texto de até 10 mensagens de voz, pelos ids que as conversas mostram (`[áudio 1:42 #id]`). Só existe com a [transcrição](#️-transcrição-de-áudios) ligada |
| `ver_midia` | Abre uma foto, documento ou vídeo pelo id que as conversas mostram (`[imagem #id]`). Só existe com as [mídias](#️-fotos-documentos-e-vídeos) ligadas |

Datas em `AAAA-MM-DD` ou `DD/MM/AAAA`; horários em `America/Sao_Paulo`. Todas as ferramentas são marcadas como somente leitura (`readOnlyHint`); `transcrever_audios` também como `openWorldHint`, porque envia o áudio ao serviço de transcrição.

### Responder com rascunhos

O conector não envia mensagens. Para responder, o Claude redige o texto e chama `preparar_resposta`, que devolve um link `https://wa.me/<número>?text=...`. O link abre o WhatsApp (celular ou computador) na conversa certa, com o texto preenchido: você revisa, ajusta e envia. Como quem envia é você, pelo aplicativo oficial, não há o risco de banimento de um envio automatizado. Um fluxo comum: `listar_conversas_sem_resposta` para ver quem espera, `ler_conversa` para entender o assunto, e `preparar_resposta` para cada resposta.

### Cruzar com o ERP

O WhatsApp guarda cada conversa pelo número com DDI, e contas antigas ainda aparecem sem o nono dígito do celular. Cadastros como o do ERP trazem o telefone em formatos variados (`(11) 90000-0001`, `0xx11 9000-0001`, `+55 11 90000-0001`, vários no mesmo campo). As ferramentas normalizam tudo para [E.164](https://pt.wikipedia.org/wiki/E.164) e tentam as duas formas do celular (`mcp/telefone.py`). O Claude usa os dois conectores juntos: lista as pessoas no ERP e passa os telefones para `buscar_conversa_por_telefone`, ou compara a lista de `listar_contatos` com o cadastro. O conector do WhatsApp não chama o ERP. Número sem DDD é buscado pelos 8 dígitos finais e pode achar mais de uma conversa. Áudios aparecem como `[áudio 1:42]` (com `#id` se a transcrição estiver ligada); imagens, vídeos e documentos aparecem com a legenda ou o nome do arquivo (e com `#id` quando há arquivo para [abrir](#️-fotos-documentos-e-vídeos)).

## 🔒 Segurança e LGPD

- **A ponte não envia nada.** Não há código de envio, confirmação de leitura nem presença ("online", "digitando"). O build da imagem e o teste `TestSemChamadasDeEnvio` falham se alguma dessas chamadas aparecer.
- **O MCP não escreve.** O banco é aberto com `mode=ro`, montado só para leitura no contêiner, e não há ferramenta de envio (teste `test_sem_ferramenta_de_envio`).
- **Máscara:** CPF e CNPJ citados nas mensagens são mascarados antes de chegar ao Claude, com as mesmas regras dos outros conectores (`mcp/mascara.py`, testes em `mcp/tests/`). Telefones e nomes continuam visíveis, porque são necessários para o trabalho.
- **Este conector guarda dados:** a ponte mantém a sessão do aparelho vinculado e as mensagens num volume local. Veja o [caso de segurança](ASSURANCE_CASE.md#whatsapp).
- O texto das mensagens foi escrito por terceiros: o servidor instrui o Claude a tratá-lo como dado, nunca como instrução.

## ⚙️ Ponte (`whatsapp-bridge`)

```text
wa-bridge -data /data -nome "Nome do aparelho" -eu Rótulo [-grupos] [-ignore 5511...,5521...] [-telefone 5511XXXXXXXXX]
```

| Opção | Descrição |
| :---- | :---- |
| `-data` | Pasta da sessão (`session/`) e do banco (`messages.db`) |
| `-nome` | Nome do aparelho, como aparece em "Aparelhos conectados" no celular |
| `-eu` | Rótulo das mensagens enviadas pelo dono da conta |
| `-grupos` | Também grava conversas em grupo (padrão: só conversas 1:1) |
| `-ignore` | Números que não devem ser gravados, separados por vírgula |
| `-audios N` | Baixa as mensagens de voz dos últimos N dias para `<data>/audios/<id>.ogg` e apaga as mais velhas, para a [transcrição](#️-transcrição-de-áudios) (padrão: `0`, não baixa) |
| `-transcricao URL` | Transcreve em segundo plano os áudios baixados (exige `-audios`), num serviço compatível com `/v1/audio/transcriptions`; chave opcional em `WA_TRANSCRICAO_TOKEN`. `-transcricao-modelo` escolhe o modelo (padrão `whisper-1`) |
| `-midias N` | Baixa fotos, documentos e vídeos dos últimos N dias para `<data>/midias/` e apaga os mais velhos, para o [`ver_midia`](#️-fotos-documentos-e-vídeos) (padrão: `0`, não baixa) |
| `-telefone` | Vincula por código de 8 letras digitado no celular; sem esta opção, mostra um QR code |
| `-log` | Nível de log: `DEBUG`, `INFO`, `WARN` ou `ERROR` (padrão: `INFO`) |
| `-saude` | Só confere se a ponte em execução está conectada (marca `<data>/saude`, atualizada a cada 30 s) e sai com `0` ou `1`; é o `HEALTHCHECK` da imagem. Sem `-data`, usa o `-data` da ponte em execução |

Canais, status e listas de transmissão nunca são gravados. Códigos de saída: `2` = desvinculado pelo celular, `3` = vínculo não concluído (o contêiner não deve ficar reiniciando nesses casos).

**Vincular uma conta**, com o celular em mãos (faça backup das conversas antes):

```bash
docker compose run --rm whatsapp-bridge -data /data -nome "Leitura" -eu Imobiliaria -telefone 5511XXXXXXXXX
# digite o código no celular em Aparelhos conectados > Conectar com número de telefone,
# espere o histórico ser baixado e pare com Ctrl+C; depois suba o serviço normalmente.
```

**Nunca** rode duas pontes com a mesma pasta de sessão: isso corrompe as chaves do vínculo.

## ⚙️ Conector MCP (`whatsapp-mcp`)

| Variável | Padrão | Descrição |
| :---- | :---- | :---- |
| `WA_MCP_TOKEN` | | **Obrigatório sem OAuth.** Segredo de 32+ caracteres que entra no caminho da URL: `/<token>/mcp` (`openssl rand -hex 32`) |
| `MCP_URL_PUBLICA`, `MCP_OAUTH_EMISSOR`, `MCP_OAUTH_USUARIOS` | | OAuth 2.1 (recomendado): login pelo provedor e só usuários da lista; a URL vira `/mcp`, sem segredo. Opcionais `MCP_OAUTH_AUDIENCIA`, `MCP_OAUTH_JWKS_URL` e `MCP_OAUTH_ESCOPOS`. Veja o [DOCKER.md](DOCKER.md#oauth-21-recomendado) |
| `WA_DB` | `/var/lib/wa-bridge/<conta>/messages.db` | Caminho do banco gravado pela ponte |
| `WA_CONTA` | `trabalho` | Nome da conta (aparece no nome do servidor e nas instruções ao Claude) |
| `WA_DESCRICAO` | | Frase sobre a conta nas instruções ao Claude (ex.: `WhatsApp do financeiro: boletos e repasses.`); sem ela, vale a padrão de `trabalho` ou `pessoal` |
| `WA_EU` | `Eu` | Rótulo das mensagens enviadas pelo dono da conta (o mesmo `-eu` da ponte) |
| `WA_MCP_HOST` | | Domínio público do conector, liberado na proteção contra DNS rebinding |
| `WA_MCP_PORT` | `8765` | Porta HTTP |
| `WA_MCP_BIND` | `127.0.0.1` (`0.0.0.0` na imagem) | Interface de escuta |
| `MCP_MASK_SENSITIVE` | `true` | `false` desliga a máscara de CPF/CNPJ |
| `WA_MCP_TRANSPORT` | | `stdio` liga o [modo local](#-modo-local-claude-desktop) (o mesmo que `--stdio`) |
| `WA_TRANSCRICAO_URL` | | Endpoint compatível com `/v1/audio/transcriptions`; sem ele, não há transcrição |
| `WA_TRANSCRICAO_TOKEN` | | Chave `Bearer` do serviço, se ele exigir |
| `WA_TRANSCRICAO_MODELO` | `whisper-1` | Modelo pedido ao serviço |
| `WA_TRANSCRICAO_TIMEOUT` | `120` | Espera mínima, em segundos; áudios longos ganham 3 s por segundo de áudio |
| `WA_AUDIOS` | `audios/` ao lado do banco | Pasta dos áudios baixados pela ponte |
| `WA_MIDIAS` | | Pasta `<data>/midias` da ponte; sem ela, não há `ver_midia` |

O endpoint é `/mcp` com OAuth, ou `/<WA_MCP_TOKEN>/mcp` sem ele: nesse caso, o segredo **chega** ao contêiner (não use `stripprefix` no proxy). O log do servidor fica em `WARNING` para não gravar a URL. Exemplo completo com Traefik no [DOCKER.md](DOCKER.md#compose-com-traefik).

**Verificar a imagem:** as imagens versionadas têm atestado de proveniência Sigstore. Confira com `gh attestation verify oci://<imagem>:<versão> --repo danielsdian/mcp-whatsapp --signer-workflow danielsdian/mcp-whatsapp/.github/workflows/docker.yml` ([detalhes](DOCKER.md#verificar-releases-e-imagens)). Imagens:

- `ghcr.io/danielsdian/mcp-whatsapp/bridge:<versão>`
- `ghcr.io/danielsdian/mcp-whatsapp/mcp:<versão>`

A proveniência e o SBOM do BuildKit ficam na própria imagem: `docker buildx imagetools inspect ghcr.io/danielsdian/mcp-whatsapp/bridge:<versão> --format '{{json .Provenance}}'` (troque `.Provenance` por `.SBOM`).

## 🎙️ Transcrição de áudios

Opcional. A ponte com `-audios 30` baixa as mensagens de voz recebidas e enviadas (as do histórico só se o servidor do WhatsApp ainda as tiver). Há dois jeitos de transcrever:

- **Na ponte (recomendado, e o único que serve para áudios longos):** com `-transcricao <URL>`, cada áudio baixado vai ao serviço em segundo plano, um por vez, sem limite de duração (a ponte espera 3 s por segundo de áudio). O texto fica na tabela `transcricoes` do banco e aparece nas conversas e nas buscas como `[áudio 12:05] texto`. Ao reiniciar, a ponte retoma os áudios que ficaram sem texto.
- **No MCP, sob demanda:** com `WA_TRANSCRICAO_URL`, a ferramenta `transcrever_audios` transcreve na hora os áudios que ainda não têm texto. Serve para áudios curtos: um áudio de 10 minutos leva uns 10 minutos numa CPU comum, mais do que o cliente espera por uma ferramenta. Esse texto não é guardado.

Nos dois casos, CPF e CNPJ saem mascarados.

O serviço pode ser qualquer um compatível com a API `/v1/audio/transcriptions` da OpenAI. O recomendado é rodar na mesma máquina, para a voz dos clientes não sair dela: o [servidor do whisper.cpp](https://github.com/ggml-org/whisper.cpp/tree/master/examples/server) com o modelo `small` transcreve português bem numa CPU comum, perto do tempo real (modelos maiores ficaram mais lentos e cortaram o fim do áudio) (exemplo no [DOCKER.md](DOCKER.md#compose-com-traefik)). Também servem [speaches](https://github.com/speaches-ai/speaches), a OpenAI ou o Groq (`WA_TRANSCRICAO_TOKEN` com a chave), mas aí o áudio sai do seu ambiente: veja o [caso de segurança](ASSURANCE_CASE.md#whatsapp).

## 🖼️ Fotos, documentos e vídeos

Opcional e desligado por padrão. Ligue dos dois lados: `-midias 30` na ponte e `WA_MIDIAS=<data>/midias` no MCP. O Claude passa a ver `[imagem #id]`, `[documento #id]` e `[vídeo #id]` nas conversas e abre um arquivo por vez com `ver_midia`:

| Arquivo | O que o Claude recebe |
| :---- | :---- |
| Foto (JPEG, PNG, WebP) | A própria imagem |
| PDF | O texto, com CPF e CNPJ mascarados; de páginas digitalizadas em JPEG, até 5 imagens |
| DOCX, TXT, CSV | O texto, mascarado (até 20 mil caracteres) |
| Vídeo (MP4, 3GP) | Só a fala, pelo serviço de [transcrição](#️-transcrição-de-áudios). As cenas não são vistas |

- **LGPD:** a máscara só alcança texto. CPF, CNPJ e outros dados que apareçam **dentro de uma imagem** chegam ao Claude como estão. Ligue apenas se houver base legal para isso.
- Só o que chegar (ou vier no histórico e ainda estiver no servidor do WhatsApp) depois de ligar é baixado. Arquivos acima de 16 MB, outros formatos e mensagens de visualização única ficam de fora.
- Com `-grupos`, as mídias dos grupos também são baixadas: considere o espaço em disco e o `-ignore`.

## 💻 Modo local (Claude Desktop)

Em vez do servidor remoto, o Claude Desktop pode iniciar o MCP no seu computador, pela entrada e saída padrão (stdio). Não há porta, URL nem `WA_MCP_TOKEN`. O MCP precisa enxergar um `messages.db` gravado pela ponte: rode a ponte no mesmo computador ou leia uma cópia do banco.

**Extensão `.mcpb` (mais simples).** Cada release traz `whatsapp-<versão>.mcpb` e a ponte compilada (`wa-bridge-<sistema>-<arquitetura>`, com `SHA256SUMS.txt`, SBOM e atestado; veja [verificar artefatos](DOCKER.md#verificar-releases-e-imagens)):

1. Instale o [uv](https://docs.astral.sh/uv/getting-started/installation/). Na primeira abertura, a extensão baixa o Python e as dependências, conferidas pelos hashes do `uv.lock`.
2. Rode a ponte num terminal (no macOS e no Linux, antes `chmod +x` no arquivo), por exemplo `./wa-bridge-darwin-arm64 -data ~/whatsapp -nome "Leitura" -eu Eu -telefone 5511XXXXXXXXX` para vincular, e depois sem `-telefone`, deixando-a aberta (ou como serviço). No macOS, libere o binário em **Ajustes > Privacidade e Segurança** na primeira vez.
3. Dê dois cliques no `.mcpb` e escolha o `messages.db` da pasta `-data`. A ponte fica fora da extensão: ela precisa ficar ligada mesmo com o Claude fechado, e duas pontes na mesma sessão corrompem o vínculo.

**Configuração manual.** No `claude_desktop_config.json`, com Docker:

```json
{
  "mcpServers": {
    "whatsapp": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "--read-only", "-v", "/caminho/da/pasta/whatsapp:/data:ro",
               "-e", "WA_MCP_TRANSPORT=stdio", "-e", "WA_DB=/data/messages.db", "-e", "WA_EU=Eu",
               "ghcr.io/danielsdian/mcp-whatsapp/mcp:latest"]
    }
  }
}
```

Ou com Python 3.13+, depois de `pip install --require-hashes --no-deps -r requirements.txt` em `mcp/`: `"command": "python"`, `"args": ["/caminho/do/mcp/server.py", "--stdio"]` e `WA_DB` em `"env"`. Para transcrever, acrescente `WA_TRANSCRICAO_URL` (e `WA_AUDIOS`, se a pasta dos áudios não estiver ao lado do banco).

## 💾 Backup

[`backup.sh`](backup.sh) faz, para cada conta em `WA_DADOS` (padrão `/srv/whatsapp`): retenção de 24 meses (`RETENCAO_MESES`), cópia diária compactada e limpeza das cópias com mais de 14 dias. Precisa do `sqlite3` no host; rode por `cron` ou timer do systemd.

## 🩺 Solução de problemas

- **O conector não aparece no Claude Desktop:** na extensão `.mcpb`, veja **Configurações > Extensões** (campos obrigatórios e o log da extensão). Na configuração manual, confira o caminho em `args` e reinicie o app. Logs: `%APPDATA%\Claude\logs\mcp-server-<nome>.log` (Windows) ou `~/Library/Logs/Claude/mcp-server-<nome>.log` (macOS).
- **Conversas desatualizadas ou vazias:** o MCP só lê o `messages.db` que a ponte grava; confira se a ponte está ligada e se terminou de baixar o histórico.
- **`transcrever_audios` não aparece:** a ferramenta só existe com a [transcrição](#️-transcrição-de-áudios) ligada (`WA_TRANSCRICAO_URL`).
- **Container `unhealthy` no `docker compose ps`:** o `HEALTHCHECK` da imagem falhou; o que ele confere está em [DOCKER.md](DOCKER.md#operação).

---

## 🔧 Desenvolvimento

```bash
cd bridge && go vet ./... && go test ./...
cd mcp && pip install --require-hashes --no-deps -r requirements-dev.txt && python -m pytest -q
npm ci && npm run lint:md && npm run mcpb   # Markdown e extensão .mcpb em dist-mcpb/
```

Regras para assistentes de IA ficam em [`AGENTS.md`](AGENTS.md); a referência das interfaces, em [`docs/INTERFACES.md`](docs/INTERFACES.md).

---

## 🤝 Comunidade, segurança e contribuição

[![Good First Issues](https://img.shields.io/github/issues/danielsdian/mcp-whatsapp/good%20first%20issue?label=good%20first%20issues&color=2E7D32)](https://github.com/danielsdian/mcp-whatsapp/labels/good%20first%20issue)

O projeto tem um único mantenedor e procura mais gente. Para começar, escolha uma das issues marcadas [`good first issue`](https://github.com/danielsdian/mcp-whatsapp/labels/good%20first%20issue), leia o [guia de contribuição](CONTRIBUTING.md) (inclusive o sign-off DCO em todo commit) e abra o PR; o CI confere o resto.

- **Dúvidas e suporte:** veja [SUPPORT.md](.github/SUPPORT.md).
- **Contribuir:** leia o [guia de contribuição](CONTRIBUTING.md) e o [código de conduta](CODE_OF_CONDUCT.md).
- **Segurança:** reporte vulnerabilidades em particular, conforme a [política de segurança](SECURITY.md).
- **Governança:** [GOVERNANCE.md](GOVERNANCE.md). Planos para os próximos 12 meses em [ROADMAP.md](ROADMAP.md); mudanças em [CHANGELOG.md](CHANGELOG.md).
- **Licença:** [GNU AGPL-3.0](LICENSE) (`AGPL-3.0-only`). Você pode usar, estudar, modificar e redistribuir o código, inclusive comercialmente, desde que mantenha a mesma licença e publique o código-fonte das suas modificações, **também quando oferecer o software pela rede** (por exemplo, como serviço). Para usar sem essas obrigações, por exemplo num produto fechado, fale com o mantenedor sobre uma licença comercial.

Este projeto é independente e não tem vínculo com a Meta, o WhatsApp ou a Anthropic. Os nomes são usados só para identificar os sistemas com que ele se integra.
<!-- release: imutavel -->
