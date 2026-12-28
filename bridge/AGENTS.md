# Ponte (`bridge/`, Go)

As regras gerais estão no [`AGENTS.md`](../AGENTS.md) da raiz.

- `bridge/` (Go, whatsmeow): vincula-se ao número como aparelho conectado e **só grava** mensagens num SQLite. Nunca chame envio, confirmação de leitura ou presença (`SendMessage`, `MarkRead`, `SendPresence`, `SendChatPresence`): o Dockerfile e o teste `TestSemChamadasDeEnvio` falham se aparecerem.
- Organização do código: `main.go` (flags e vínculo), `eventos.go` (eventos e histórico), `armazenamento.go` (esquema e gravação), `nomes.go`, `mensagem.go` (`describe`) `audios.go` (download opcional das mensagens de voz com `-audios N`, via `Download`, e limpeza por prazo) `midias.go` (download opcional de fotos, documentos e vídeos com `-midias N`, para `<data>/midias/<id>.<extensão>`; o formato vai na extensão, sem tabela nova), `transcricao.go` (com `-transcricao URL`, transcreve em segundo plano e grava na tabela `transcricoes`, a única tabela nova permitida além de `chats` e `messages`) e `saude.go` (marca `<data>/saude` enquanto conectada e modo `-saude`, o HEALTHCHECK da imagem distroless).
