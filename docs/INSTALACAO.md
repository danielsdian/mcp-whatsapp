# Instalar o conector do WhatsApp

Siga **um** dos dois caminhos.

| Caminho | Quando usar | Precisa ficar ligado |
| :---- | :---- | :---- |
| [A. No seu computador](#a-no-seu-computador-windows) | Só o Claude Desktop, sem servidor | O computador, com a ponte aberta |
| [B. Em um servidor](#b-em-um-servidor-docker) | Claude na web e no celular | O servidor |

São duas peças: a **ponte** (`wa-bridge`) se vincula ao número como o WhatsApp Web e grava as mensagens; o **conector** só lê o que ela gravou.

> **Risco:** a ponte usa o protocolo do WhatsApp Web, o que viola os Termos de Serviço e pode banir o número.

## Credenciais

| O quê | Onde nasce | Onde vai | Caminho |
| :---- | :---- | :---- | :---- |
| Código de vínculo (8 letras) | A ponte mostra no terminal | No celular | A e B |
| `WA_MCP_TOKEN` (segredo da URL) | Você gera com `openssl rand -hex 32` | `.env` do servidor e URL no Claude | B |
| Chave de transcrição (opcional) | No serviço externo, se usar um | Configuração da ponte ou do conector | A e B |

Não há senha do WhatsApp nem chave de API da Meta.

## A. No seu computador (Windows)

Em macOS e Linux, troque o binário e a pasta.

1. **Instale o uv** (a extensão precisa dele):

   ```powershell
   winget install --id=astral-sh.uv -e
   ```

2. **Baixe da [última release](https://github.com/danielsdian/mcp-whatsapp/releases/latest):** `whatsapp-<versão>.mcpb`, `wa-bridge-windows-amd64.exe` e `SHA256SUMS.txt`.

3. **Confira o binário.** O valor deve ser igual ao da linha dele em `SHA256SUMS.txt`:

   ```powershell
   Get-FileHash .\wa-bridge-windows-amd64.exe -Algorithm SHA256
   ```

4. **Vincule o número** (DDI, DDD e número, só dígitos):

   ```powershell
   $dados = "$env:USERPROFILE\whatsapp"
   .\wa-bridge-windows-amd64.exe -data $dados -nome "Leitura" -eu Eu -telefone 5511XXXXXXXXX
   ```

   No celular: **Aparelhos conectados > Conectar um aparelho > Conectar com número de telefone** e digite o código em até 2 minutos. Se o Windows avisar que o programa é desconhecido, só prossiga depois de conferir o hash.

5. **Deixe a janela aberta** até o histórico chegar (linhas `Histórico: N mensagens processadas`).

6. **Instale a extensão:** dois cliques no `.mcpb` e escolha `whatsapp\messages.db` na sua pasta de usuário.

7. **Teste** no Claude Desktop: "liste minhas conversas do WhatsApp".

### Ligar a ponte junto com o Windows

No **Agendador de Tarefas**, crie uma tarefa básica:

- **Disparador:** ao fazer logon.
- **Programa:** o caminho do `wa-bridge-windows-amd64.exe`.
- **Argumentos:** `-data "C:\Users\voce\whatsapp" -nome "Leitura" -eu Eu`
- **Depois de criar:** em Propriedades > Configurações, desmarque "Interromper a tarefa se ela for executada por mais de 3 dias".

Nunca rode duas pontes na mesma pasta: isso corrompe o vínculo.

## B. Em um servidor (Docker)

Precisa de Docker com Compose, um Traefik já funcionando na rede `proxy` e um domínio apontando para o servidor.

### 1. Pasta e permissões

Use uma pasta só deste conector: o passo 2 grava um `.env` e apagaria o que já existisse nela.

A ponte grava como uid 65532 e o conector lê como uid 10001, pelo grupo 65532:

```bash
mkdir -p mcp-whatsapp && cd mcp-whatsapp
mkdir -p data/whatsapp
sudo chown 65532:65532 data/whatsapp
sudo chmod 750 data/whatsapp
```

### 2. Arquivo `.env`

```bash
umask 077
cat > .env <<FIM
MCP_DOMINIO=mcp.exemplo.com.br
WA_VERSAO=0.10.0
WA_MCP_TOKEN=$(openssl rand -hex 32)
FIM
```

Troque o domínio. Confira em Releases qual é a versão mais recente.

### 3. Arquivo `compose.yaml`

```yaml
services:
  whatsapp-bridge:
    image: ghcr.io/danielsdian/mcp-whatsapp/bridge:${WA_VERSAO:?defina no .env}
    restart: unless-stopped
    read_only: true
    command: ["-data", "/data", "-nome", "Leitura", "-eu", "Imobiliaria"]
    volumes:
      - ./data/whatsapp:/data

  whatsapp-mcp:
    image: ghcr.io/danielsdian/mcp-whatsapp/mcp:${WA_VERSAO:?defina no .env}
    restart: unless-stopped
    read_only: true
    group_add: ["65532"]
    tmpfs:
      - /tmp
      - /data/session:mode=000
    volumes:
      - ./data/whatsapp:/data:ro
    environment:
      WA_DB: /data/messages.db
      WA_EU: Imobiliaria
      WA_MCP_TOKEN: ${WA_MCP_TOKEN:?defina no .env}
      WA_MCP_HOST: ${MCP_DOMINIO:?defina no .env}
    networks: [proxy]
    labels:
      - traefik.enable=true
      - traefik.http.routers.mcp-whatsapp.rule=Host(`${MCP_DOMINIO}`) && PathPrefix(`/${WA_MCP_TOKEN}/`)
      - traefik.http.routers.mcp-whatsapp.entrypoints=websecure
      - traefik.http.routers.mcp-whatsapp.tls.certresolver=letsencrypt
      - traefik.http.services.mcp-whatsapp.loadbalancer.server.port=8765

networks:
  proxy:
    external: true
```

Ajuste `entrypoints` e `certresolver` aos nomes do seu Traefik.

### 4. Vincule antes de subir

```bash
docker compose run --rm whatsapp-bridge -data /data -nome "Leitura" -eu Imobiliaria -telefone 5511XXXXXXXXX
```

Digite o código no celular, espere o histórico e pare com `Ctrl+C`. Se subir sem vincular, o contêiner fica reiniciando.

### 5. Suba e confira

```bash
docker compose up -d
docker compose ps
```

Depois de cerca de um minuto, os dois devem estar `healthy`. Teste a URL pública sem mostrar o segredo:

```bash
set -a; . ./.env; set +a
curl -s -o /dev/null -w '%{http_code}\n' -X POST "https://$MCP_DOMINIO/$WA_MCP_TOKEN/mcp" \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"teste","version":"1"}}}'
```

| Resposta | Significa | O que fazer |
| :---- | :---- | :---- |
| `200` | Funcionando | Siga para o passo 6 |
| `404` | Token ou rota errados | Compare o `.env` com os labels (abaixo) |
| `421` | Domínio diferente do `WA_MCP_HOST` | Corrija `MCP_DOMINIO` e rode `docker compose up -d` |

Para ver a rota sem expor o segredo (`${...}` escrito por extenso é variável que não foi substituída):

```bash
docker inspect -f '{{index .Config.Labels "traefik.http.routers.mcp-whatsapp.rule"}}' \
  "$(docker compose ps -q whatsapp-mcp)" | sed -E 's/[A-Fa-f0-9]{32,}/***/g'
```

### 6. Adicione no Claude

**Configurações > Conectores > Adicionar conector personalizado**, com a URL `https://SEU_DOMINIO/SEU_TOKEN/mcp`. A URL é uma senha: não cole em chat, issue nem captura de tela.

Para mais de um número, repita com outra pasta, outro token, outros nomes de serviço e de rota. Transcrição de áudio e OAuth 2.1: veja o [DOCKER.md](../DOCKER.md).

## Se algo der errado

| Sintoma | Causa provável |
| :---- | :---- |
| `unable to open database file` no conector | Permissões da pasta (passo B1) ou `messages.db` ainda não existe |
| Ponte `unhealthy` | Sem vínculo, ou sem conexão há 3 minutos |
| Ponte encerra com código 2 | Desvinculada pelo celular: apague `session/` e vincule de novo |
| Ponte encerra com código 3 | O código expirou: rode o vínculo de novo |
| Conversas vazias ou antigas | A ponte está parada |
