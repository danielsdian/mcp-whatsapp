# WhatsApp somente leitura (código das imagens)

Usado por o compose.yaml do servidor.

- bridge/: ponte whatsmeow que só grava mensagens (sem código de envio; o build falha se encontrar).
- mcp/: conector MCP somente leitura para o Claude.
- backup.sh: backup diário e retenção, rodado pelo wa-backup.timer do host.
