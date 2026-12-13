# WhatsApp somente leitura para o Claude

Duas imagens, publicadas no GHCR a cada push na `main`:

- `bridge`: ponte [whatsmeow](https://github.com/tulir/whatsmeow) que se vincula ao número como aparelho conectado e **só grava** as mensagens num SQLite. Não tem código de envio, não marca como lida e não publica presença; o build falha se encontrar chamadas de envio.
- `mcp`: servidor MCP (Streamable HTTP) **somente leitura** sobre esse banco, com as ferramentas `listar_conversas`, `ler_conversa`, `buscar_mensagens` e `mensagens_recentes`.

Uma dupla ponte + conector por conta. Exemplo de uso com Traefik em `compose.yaml` (fora deste repositório).

## Ponte

```
wa-bridge -data /data -nome "Nome do aparelho" -eu Rótulo [-grupos] [-ignore 5511...,5521...] [-telefone 5511XXXXXXXXX]
```

`-telefone` vincula por código de 8 letras; sem ele, mostra QR code. Códigos de saída: 2 = desvinculado pelo celular, 3 = vínculo não concluído.

## Conector

Variáveis: `WA_CONTA`, `WA_EU`, `WA_DB`, `WA_MCP_TOKEN` (segredo no caminho `/<token>/mcp`, 32+ caracteres), `WA_MCP_HOST`, `WA_MCP_PORT`, `WA_MCP_BIND`.
Abre o banco com `mode=ro`. Exponha só atrás de HTTPS e de uma lista de IPs da Anthropic.

## Backup

`backup.sh`: backup diário (14 cópias) e retenção de 24 meses de cada `messages.db`.

Uso não oficial do WhatsApp: viola os Termos de Serviço e há risco de banimento do número.
