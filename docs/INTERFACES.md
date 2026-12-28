# Interfaces externas

<!-- Gerado por scripts/gerar-interfaces.mjs (npm run interfaces). Não edite à mão. -->

Referência das interfaces do conector: ferramentas MCP, rotas HTTP e variáveis de ambiente.

- **Saída:** CPF/CNPJ no texto das mensagens passam pela máscara LGPD (`mcp/mascara.py`); erros voltam com `isError`.
- **Somente leitura:** nenhuma ferramenta envia mensagens; `preparar_resposta` devolve um link para o usuário enviar. `transcrever_audios` só existe com `WA_TRANSCRICAO_URL`, e `ver_midia`, com `WA_MIDIAS`.

## Ferramentas MCP

### whatsapp (10)

| Ferramenta | Modo | Parâmetros (`?` = opcional) |
| :---- | :---- | :---- |
| `buscar_conversa_por_telefone` | leitura | `telefones`, `mensagens?` |
| `buscar_mensagens` | leitura | `termo`, `contato?`, `de?`, `ate?`, `limite?` |
| `ler_conversa` | leitura | `contato`, `de?`, `ate?`, `ultimas?` |
| `listar_contatos` | leitura | `busca?`, `limite?` |
| `listar_conversas` | leitura | `busca?`, `ativas_nos_ultimos_dias?`, `limite?` |
| `listar_conversas_sem_resposta` | leitura | `dias?`, `limite?` |
| `listar_mensagens_recentes` | leitura | `horas?`, `limite?` |
| `preparar_resposta` | leitura | `contato`, `texto` |
| `transcrever_audios` | leitura | `ids` |
| `ver_midia` | leitura | `id` |

## Rotas HTTP

| Rota | Método | Serviço | Uso |
| :---- | :---- | :---- | :---- |
| `/.well-known/oauth-protected-resource` | `GET` | MCP, com OAuth | Metadados do recurso protegido (RFC 9728) |
| `/mcp` ou `/<WA_MCP_TOKEN>/mcp` | `POST` | MCP | MCP Streamable HTTP; `/mcp` só com OAuth |

## Variáveis de ambiente

Comentários e exemplos em [`.env.example`](../.env.example); detalhes no [README](../README.md).

| Variável | Grupo | Obrigatória | Exemplo ou padrão |
| :---- | :---- | :---- | :---- |
| `WA_MCP_TOKEN` | whatsapp | sim | - |
| `WA_DB` | whatsapp | não | `/data/messages.db` |
| `WA_CONTA` | whatsapp | não | `trabalho` |
| `WA_DESCRICAO` | whatsapp | não | - |
| `WA_EU` | whatsapp | não | `Eu` |
| `WA_MCP_HOST` | whatsapp | não | `mcp.exemplo.com.br` |
| `WA_MCP_PORT` | whatsapp | não | `8765` |
| `WA_MCP_BIND` | whatsapp | não | `127.0.0.1` |
| `WA_MCP_TRANSPORT` | whatsapp | não | `stdio` |
| `WA_TRANSCRICAO_URL` | whatsapp | não | `http://whisper:8080/v1/audio/transcriptions` |
| `WA_TRANSCRICAO_TOKEN` | whatsapp | não | - |
| `WA_TRANSCRICAO_MODELO` | whatsapp | não | `whisper-1` |
| `WA_TRANSCRICAO_TIMEOUT` | whatsapp | não | `120` |
| `WA_AUDIOS` | whatsapp | não | `/data/audios` |
| `WA_MIDIAS` | whatsapp | não | `/data/midias` |
| `MCP_URL_PUBLICA` | whatsapp | não | `https://mcp.exemplo.com.br/whatsapp/mcp` |
| `MCP_OAUTH_EMISSOR` | whatsapp | não | `https://auth.exemplo.com.br` |
| `MCP_OAUTH_USUARIOS` | whatsapp | não | `pessoa@exemplo.com.br` |
| `MCP_MASK_SENSITIVE` | Opcionais --- | não | `true` |
