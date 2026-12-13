# 💬 Conector MCP: WhatsApp

Dá ao Claude acesso **somente leitura** às conversas de um número de WhatsApp: listar conversas, ler uma conversa, buscar por termo e ver as mensagens recentes. Útil para achar o que um inquilino ou proprietário combinou, resumir o dia ou levantar pendências.

São duas peças, uma dupla por número (conta):

| Peça | Linguagem | O que faz | Imagem |
| :---- | :---- | :---- | :---- |
| `bridge/` | Go ([whatsmeow](https://github.com/tulir/whatsmeow)) | Vincula-se ao número como **aparelho conectado** (como o WhatsApp Web) e só **grava** as mensagens num SQLite | `ghcr.io/danielsdian/mcp-imobiliarias/whatsapp-bridge` |
| `mcp/` | Python ([SDK MCP](https://github.com/modelcontextprotocol/python-sdk)) | Servidor MCP (Streamable HTTP) que **lê** esse banco, aberto em modo somente leitura | `ghcr.io/danielsdian/mcp-imobiliarias/whatsapp-mcp` |

> **Aviso:** o WhatsApp não tem API oficial para ler conversas de um número comum. A ponte usa o protocolo do WhatsApp Web, o que **viola os Termos de Serviço** e traz risco de **banimento do número**. Use por sua conta e risco, de preferência num número que você possa perder.

## 🧰 Ferramentas

| Ferramenta | O que faz |
| :---- | :---- |
| `listar_conversas` | Conversas com nome, número, data da última mensagem e total, com busca por nome ou número |
| `ler_conversa` | Uma conversa em ordem cronológica, com período opcional (`de`, `ate`) e limite de mensagens |
| `buscar_mensagens` | Mensagens que contêm um termo, opcionalmente de um contato e num período |
| `mensagens_recentes` | Todas as mensagens das últimas N horas, de todas as conversas |

Datas em `AAAA-MM-DD` ou `DD/MM/AAAA`; horários em `America/Sao_Paulo`. Áudios aparecem como `[mensagem de voz, não transcrita]`; imagens, vídeos e documentos aparecem com a legenda ou o nome do arquivo.

## 🔒 Somente leitura e LGPD

- **A ponte não envia nada.** Não há código de envio, confirmação de leitura nem presença ("online", "digitando"). O build da imagem e o teste `TestSemChamadasDeEnvio` falham se alguma dessas chamadas aparecer.
- **O MCP não escreve.** O banco é aberto com `mode=ro`, montado só para leitura no contêiner, e não há ferramenta de envio (teste `test_sem_ferramenta_de_envio`).
- **Máscara:** CPF e CNPJ citados nas mensagens são mascarados antes de chegar ao Claude, com as mesmas regras dos outros conectores (`mcp/mascara.py`, testes em `mcp/tests/`). Telefones e nomes continuam visíveis, porque são necessários para o trabalho.
- **Diferente dos outros conectores, este guarda dados:** a ponte mantém a sessão do aparelho vinculado e as mensagens num volume local. Veja o [caso de segurança](../../ASSURANCE_CASE.md#whatsapp).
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
| `-telefone` | Vincula por código de 8 letras digitado no celular; sem esta opção, mostra um QR code |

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
| `WA_MCP_TOKEN` | | **Obrigatório.** Segredo de 32+ caracteres que entra no caminho da URL: `/<token>/mcp` (`openssl rand -hex 32`) |
| `WA_DB` | `/var/lib/wa-bridge/<conta>/messages.db` | Caminho do banco gravado pela ponte |
| `WA_CONTA` | `trabalho` | Nome da conta (aparece no nome do servidor e nas instruções ao Claude) |
| `WA_EU` | `Eu` | Rótulo das mensagens enviadas pelo dono da conta (o mesmo `-eu` da ponte) |
| `WA_MCP_HOST` | | Domínio público do conector, liberado na proteção contra DNS rebinding |
| `WA_MCP_PORT` | `8765` | Porta HTTP |
| `WA_MCP_BIND` | `127.0.0.1` (`0.0.0.0` na imagem) | Interface de escuta |
| `MCP_MASK_SENSITIVE` | `true` | `false` desliga a máscara de CPF/CNPJ |

O endpoint é `/<WA_MCP_TOKEN>/mcp`: diferente dos conectores Node, o segredo **chega** ao contêiner (não use `stripprefix` no proxy). O log do servidor fica em `WARNING` para não gravar a URL. Exemplo completo com Traefik no [DOCKER.md](../../DOCKER.md#whatsapp).

## 💾 Backup

[`backup.sh`](backup.sh) faz, para cada conta em `WA_DADOS` (padrão `/srv/whatsapp`): retenção de 24 meses (`RETENCAO_MESES`), cópia diária compactada e limpeza das cópias com mais de 14 dias. Precisa do `sqlite3` no host; rode por `cron` ou timer do systemd.

## 🧪 Desenvolvimento

```bash
cd connectors/whatsapp/bridge && go vet ./... && go test ./...
cd connectors/whatsapp/mcp && pip install --require-hashes --no-deps -r requirements-dev.txt && python -m pytest -q
```
