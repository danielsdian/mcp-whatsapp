# Rodar em Docker (servidor remoto)

Uma dupla ponte + MCP por número (conta), com o whisper opcional para transcrever áudios. As imagens são publicadas no GHCR para `linux/amd64` e `linux/arm64`.

## Tags da imagem

Publicadas pelo workflow [`docker.yml`](.github/workflows/docker.yml):

| Tag | Quando muda | Uso |
| :---- | :---- | :---- |
| `X.Y.Z` (ex.: `0.9.1`) | Nunca: aponta sempre para a mesma release | **Recomendado no servidor:** você escolhe quando atualizar |
| `X.Y` e `X` (ex.: `0.9`, `0`) | A cada release compatível daquela linha | Recebe correções sem trocar a tag |
| `latest` | A cada release | Sempre a última release estável |
| `nightly` | A cada merge na `main` | Testar o que ainda não foi lançado |
| `sha-<commit>` | A cada merge na `main` | Fixar exatamente um commit, ou voltar atrás |

A versão e o changelog estão no [CHANGELOG](CHANGELOG.md), e as releases aparecem na página **Releases** com tags `vX.Y.Z`. As imagens `bridge` e `mcp` sempre saem juntas, com a mesma versão; o `whisper` tem versão própria (`v<whisper.cpp>-n<FFmpeg>`, workflow `whisper.yml`).

### Fixar uma versão

```yaml
services:
  whatsapp-bridge:
    image: ghcr.io/danielsdian/mcp-whatsapp/bridge:<versão>
  whatsapp-mcp:
    image: ghcr.io/danielsdian/mcp-whatsapp/mcp:<versão>
```

Para atualizar, leia o CHANGELOG, troque a versão e rode `docker compose pull && docker compose up -d`. Para voltar atrás, ponha a versão anterior de novo.

## Compose com Traefik

Uma dupla ponte + MCP por número. A ponte não tem porta nem rota no proxy; o MCP lê o mesmo volume, montado só para leitura. Detalhes e o passo a passo do vínculo no [README](README.md).

```yaml
services:
  whatsapp-bridge:
    image: ghcr.io/danielsdian/mcp-whatsapp/bridge:<versão>   # versão fixa; veja "Fixar uma versão"
    restart: unless-stopped
    read_only: true
    command: ["-data", "/data", "-nome", "Leitura", "-eu", "Imobiliaria",
              "-audios", "30", "-transcricao", "http://whisper:8080/v1/audio/transcriptions",
              "-midias", "30"]   # tudo depois de -eu é opcional
    volumes:
      - ./data/whatsapp:/data          # sessão do aparelho + messages.db: faça backup e proteja (dono 65532, chmod 750)
    networks: [default, interna]       # default: internet para o WhatsApp; interna: o whisper

  whatsapp-mcp:
    image: ghcr.io/danielsdian/mcp-whatsapp/mcp:<versão>      # versão fixa; veja "Fixar uma versão"
    restart: unless-stopped
    read_only: true
    group_add: ["65532"]               # lê o banco pelo grupo da ponte
    tmpfs:
      - /tmp
      - /data/session:mode=000         # esconde as chaves da sessão do MCP
    volumes:
      - ./data/whatsapp:/data:ro
    environment:
      WA_DB: /data/messages.db
      WA_EU: Imobiliaria
      WA_MCP_TOKEN: ${WA_MCP_TOKEN}
      WA_MCP_HOST: mcp.exemplo.com.br
      WA_TRANSCRICAO_URL: http://whisper:8080/v1/audio/transcriptions   # opcional: áudio ainda sem texto e fala de vídeo
      WA_MIDIAS: /data/midias   # opcional, com -midias na ponte: fotos vão ao Claude sem máscara (veja o README)
    networks: [proxy, interna]
    labels:
      - traefik.enable=true
      - traefik.http.routers.mcp-whatsapp.rule=Host(`mcp.exemplo.com.br`) && PathPrefix(`/${WA_MCP_TOKEN}/`)
      - traefik.http.routers.mcp-whatsapp.entrypoints=websecure
      - traefik.http.routers.mcp-whatsapp.tls.certresolver=letsencrypt
      - traefik.http.services.mcp-whatsapp.loadbalancer.server.port=8765
```

A transcrição é opcional. Sem `-audios`/`-transcricao` na ponte e sem `WA_TRANSCRICAO_URL` no MCP, nada muda. Com `-transcricao`, a ponte transcreve cada áudio assim que o baixa, um por vez e sem limite de duração, e o texto aparece direto nas conversas e nas buscas. Um serviço local, sem saída de dados, com o [servidor do whisper.cpp](https://github.com/ggml-org/whisper.cpp/tree/master/examples/server) (baixe antes o modelo [`ggml-small.bin`](https://huggingface.co/ggerganov/whisper.cpp/tree/main) para `./data/whisper`, legível pelo uid 65534; `interna` é uma rede do compose com `internal: true`). Se optar por um serviço externo de transcrição (como OpenAI ou Groq), a voz dos clientes sai do seu servidor e exige base legal na LGPD. Use a imagem `ghcr.io/danielsdian/mcp-whatsapp/whisper` (amd64 e arm64), sem build no servidor. Ela é compilada no GitHub Actions a partir de [`docker/whisper.Dockerfile`](docker/whisper.Dockerfile): um ffmpeg mínimo e estático, que só converte os formatos de áudio do WhatsApp para WAV, e o `whisper-server` com todas as variantes de CPU, das quais o ggml carrega a mais rápida que o servidor suporta. Roda sem root (uid 65534), com diretório de trabalho `/tmp`, sobre uma base distroless (`cc-debian13`): não há gerenciador de pacotes, coreutils nem bash, só o `/bin/sh` (dash) que o `whisper-server` usa para chamar o ffmpeg. O `HEALTHCHECK` é o programa `whisper-saude <porta>`; se o seu compose define um `healthcheck` próprio com `bash`, troque por `test: ["CMD", "whisper-saude", "8080"]`. O workflow acompanha as releases do whisper.cpp e do FFmpeg e recompila toda semana. Cada build passa por um teste de ponta a ponta (áudio `.ogg` transcrito pelo contêiner só leitura) e sai com SBOM e atestado de proveniência. Fixe a versão e o digest; o serviço fica isolado em rede interna sem saída, só leitura e sem capacidades:

```yaml
  whisper:
    image: ghcr.io/danielsdian/mcp-whatsapp/whisper:v1.9.6-n8.1.4@sha256:<digest>   # docker buildx imagetools inspect
    restart: unless-stopped
    user: "65534:65534"
    command: ["-m", "/models/ggml-small.bin", "-l", "pt", "-t", "3", "--convert", "--tmp-dir", "/tmp",
              "--host", "0.0.0.0", "--port", "8080", "--inference-path", "/v1/audio/transcriptions"]
    volumes:
      - ./data/whisper:/models:ro
    read_only: true
    tmpfs: [/tmp]                      # o ffmpeg grava o WAV convertido aqui
    cap_drop: [ALL]
    security_opt: [no-new-privileges=true]
    networks: [interna]   # rede sem proxy: o serviço não fica exposto
```

Use o modelo `small` e `-t` com um núcleo a menos que a CPU. Numa CPU ARM de VPS (4 núcleos, `-t 3`), ele levou 28,6 s para 30 s de áudio, com o texto completo; o `large-v3-turbo-q5_0` levou 45,7 s e cortou o final. Como a velocidade fica perto do tempo real, um áudio de 10 minutos leva uns 10 minutos: por isso a ponte transcreve em segundo plano (espera 3 s por segundo de áudio), e o texto já está pronto quando o Claude lê a conversa. A transcrição sob demanda do MCP fica para os áudios que ainda não têm texto, com a mesma regra (mínimo `WA_TRANSCRICAO_TIMEOUT`, padrão 120 s); um áudio longo pedido assim pode passar do tempo que o cliente espera por uma ferramenta. Esses tempos são de um build otimizado para a CPU do servidor; a variante que o ggml escolhe ao iniciar aparece no log (`load_backend`), e vale medir de novo no seu servidor. Para atualizar, pegue a versão e o digest com `docker buildx imagetools inspect ghcr.io/danielsdian/mcp-whatsapp/whisper:latest`, troque no compose e rode `docker compose pull whisper && docker compose up -d whisper`.

O usuário da ponte (`nonroot`, uid 65532) precisa poder gravar em `./data/whatsapp`, e o do MCP (uid 10001) lê pelo grupo 65532 (`group_add`): `sudo chown 65532:65532 data/whatsapp && sudo chmod 750 data/whatsapp`. Com `700`, o MCP não abre o banco. Sem `stripprefix`: o segredo chega ao contêiner. URL no Claude: `https://mcp.exemplo.com.br/<WA_MCP_TOKEN>/mcp`.

**Com OAuth** (recomendado), o MCP usa as variáveis de [OAuth 2.1](#oauth-21-recomendado): troque `WA_MCP_TOKEN` por `MCP_URL_PUBLICA: https://mcp.exemplo.com.br/whatsapp/mcp`, `MCP_OAUTH_EMISSOR` e `MCP_OAUTH_USUARIOS`. O endpoint vira `/mcp`, sem segredo, e os labels passam a ser:

```yaml
      - traefik.http.routers.mcp-whatsapp.rule=Host(`mcp.exemplo.com.br`) && (PathPrefix(`/whatsapp`) || PathPrefix(`/.well-known/oauth-protected-resource/whatsapp`))
      - traefik.http.routers.mcp-whatsapp.middlewares=mcp-whatsapp-strip
      - traefik.http.middlewares.mcp-whatsapp-strip.stripprefix.prefixes=/whatsapp
```

Um usuário fora da lista recebe `401`, não `403`. O limite de chamadas por minuto do WhatsApp fica no proxy (middleware `ratelimit` do Traefik).

## OAuth 2.1 (recomendado)

Com OAuth, o Claude pede login na primeira vez que você adiciona o conector, e só entra quem está na lista. O conector é só *resource server*: confere o token (JWT) emitido por um provedor OAuth externo e não guarda nada. O provedor faz login e consentimento, e precisa ter:

- **Registro dinâmico de cliente** (DCR) ou CIMD, para o Claude se registrar sozinho; ou um cliente criado à mão, com o *Client ID* informado em **Configurações avançadas** ao adicionar o conector.
- Redirect `https://claude.ai/api/mcp/auth_callback` (e `http://localhost/callback` em qualquer porta, para o Claude Code).
- PKCE S256 e access token em **JWT assinado** (RS256, ES256 ou EdDSA) com `aud` igual à URL do conector. Auth0 (com uma *API* cujo identificador é a URL do conector), Keycloak e Authentik servem.

No ambiente do serviço `whatsapp-mcp`:

```bash
MCP_URL_PUBLICA=https://mcp.exemplo.com.br/whatsapp/mcp     # exatamente a URL que vai no Claude
MCP_OAUTH_EMISSOR=https://login.exemplo.com.br/        # issuer, igual ao claim iss (com ou sem barra, como o provedor emite)
MCP_OAUTH_USUARIOS=voce@exemplo.com.br                 # e-mail ou sub permitidos, separados por vírgula
# MCP_OAUTH_AUDIENCIA=                                 # se o provedor usar outro aud (padrão: MCP_URL_PUBLICA)
# MCP_OAUTH_JWKS_URL=                                  # padrão: descoberto em <emissor>/.well-known/openid-configuration
# MCP_OAUTH_ESCOPOS=                                   # escopos exigidos em todo token
```

Quem entra na lista por **e-mail** precisa de um access token com `email` e `email_verified: true` (booleano). Sem o `email_verified`, o MCP responde `401`; nesse caso, liste o `sub` do usuário em `MCP_OAUTH_USUARIOS`. Uma entrada com `@` é tratada como e-mail e nunca casa pelo `sub`.

**Authelia:** o access token só é JWT quando o client define `access_token_signed_response_alg`, e só leva `email` e `email_verified` se a claims policy do client listar os dois (eles entram quando o escopo `email` é concedido). Se você usa e-mail na lista, confira isso no `configuration.yml` **antes** de atualizar:

```yaml
identity_providers:
  oidc:
    claims_policies:
      mcp:
        access_token:
          - email
          - email_verified
    clients:
      - client_id: claude                        # o seu client, com as demais opções que já tem
        claims_policy: mcp
        access_token_signed_response_alg: RS256
```

Referências: [claims policies](https://www.authelia.com/configuration/identity-providers/openid-connect/provider) e [clients](https://www.authelia.com/configuration/identity-providers/openid-connect/clients/).

Sem token, o MCP responde `401` apontando para `/.well-known/oauth-protected-resource/whatsapp/mcp`, que diz ao Claude qual provedor usar. Os labels do Traefik estão em [Compose com Traefik](#compose-com-traefik). Um usuário fora de `MCP_OAUTH_USUARIOS`, um token vencido, de outro emissor ou para outra URL recebe `401`; o limite de chamadas por minuto fica no proxy (middleware `ratelimit` do Traefik).

## Operação

- **Atualizar:** troque a versão no `compose.yaml` e rode `docker compose pull && docker compose up -d`.
- **Voltar uma versão:** troque a tag por uma versão anterior ou `sha-<commit>` e rode `docker compose up -d`.
- **Patches do sistema nas imagens:** as imagens base ficam fixadas por digest `@sha256`. Quando sair correção do Debian sem digest novo, bumpe `DEBIAN_UPGRADE_REV` no `mcp/Dockerfile` para invalidar o cache do BuildKit e confira as versões impressas no log do build (`dpkg-query`). No `whisper`, as correções da base distroless chegam pelo digest novo (Dependabot, semanal), e as do dash, pela recompilação semanal.
- **Verificação de saúde:** o MCP responde `ok` em `GET /healthz` (porta `WA_MCP_PORT`, fora do segredo e do OAuth); a ponte, sem porta, marca `<data>/saude` enquanto está conectada, e `wa-bridge -saude` confere a marca (fica `unhealthy` antes do primeiro vínculo e depois de 3 minutos sem conexão); o whisper usa o `GET /health` do `whisper-server`.
- **Trocar o segredo da URL:** novo `WA_MCP_TOKEN`, `docker compose up -d whatsapp-mcp` e atualize o conector no Claude.
- **Migrar das imagens do monorepo:** troque `ghcr.io/danielsdian/mcp-superlogica-imobiliarias/whatsapp-bridge`, `whatsapp-mcp` e `whisper` por `ghcr.io/danielsdian/mcp-whatsapp/bridge`, `mcp` e `whisper`, com a mesma versão ou mais nova. Volumes e variáveis não mudam.

## Verificar releases e imagens

Cada release traz `SHA256SUMS.txt`, SBOM CycloneDX (`whatsapp-sbom.cdx.json` do Python e `whatsapp-bridge-sbom.cdx.json` da ponte Go, gerado com `cyclonedx-gomod`), VEX, proveniência [SLSA Build Level 3](ASSURANCE_CASE.md#conformidade-slsa-build-level-3) e atestado Sigstore do GitHub; as imagens Docker têm SBOM e proveniência do BuildKit.

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing
gh attestation verify whatsapp-<versão>.mcpb --repo danielsdian/mcp-whatsapp \
  --signer-workflow danielsdian/mcp-whatsapp/.github/workflows/release-mcpb.yml
```

`--signer-workflow` garante que o arquivo foi gerado pelo workflow de build deste repositório, e não por outro workflow qualquer do mesmo repo. A proveniência (SLSA Build Level 3) também vai na release, como `<tag>.intoto.jsonl`, para conferir sem consultar a API de atestados do GitHub (`--bundle v<versão>.intoto.jsonl`).

As releases que trazem `<tag>.sigstore.json` são anteriores a essa forma de assinar: use `release.yml` como `--signer-workflow` e o `.sigstore.json` como `--bundle`; o `.intoto.jsonl` delas é do [slsa-github-generator](https://github.com/slsa-framework/slsa-github-generator) e se confere com o [slsa-verifier](https://github.com/slsa-framework/slsa-verifier) (`--source-uri github.com/danielsdian/mcp-whatsapp --source-branch main`).

As releases nascem como rascunho e só são publicadas depois que as imagens e todos os arquivos foram anexados, tornando-se imutáveis após a publicação.

As imagens Docker do GHCR também têm atestado Sigstore de proveniência, gravado no registro e ligado ao digest da imagem. O `gh` resolve a tag para o digest da imagem e confere o atestado desse digest:

```bash
gh attestation verify oci://ghcr.io/danielsdian/mcp-whatsapp/bridge:<versão> --repo danielsdian/mcp-whatsapp \
  --signer-workflow danielsdian/mcp-whatsapp/.github/workflows/docker.yml
```

A proveniência (SLSA Build Level 3) é assinada no workflow reutilizável `docker.yml`, em job separado do que compila, e fica no registro ao lado da imagem. Imagens publicadas antes dessa forma de assinar também têm a proveniência do `generator_container_slsa3`, conferida com `slsa-verifier verify-image ghcr.io/danielsdian/mcp-whatsapp/bridge@sha256:<digest> --source-uri github.com/danielsdian/mcp-whatsapp --source-branch main`.

O mesmo vale para `mcp`. A imagem `whisper` é compilada e atestada no workflow reutilizável `whisper-imagem.yml` (SLSA Build Level 3):

```bash
gh attestation verify oci://ghcr.io/danielsdian/mcp-whatsapp/whisper:<versão> --repo danielsdian/mcp-whatsapp \
  --signer-workflow danielsdian/mcp-whatsapp/.github/workflows/whisper-imagem.yml
```

A proveniência e o SBOM do BuildKit continuam disponíveis com `docker buildx imagetools inspect <imagem> --format '{{json .Provenance}}'`.
