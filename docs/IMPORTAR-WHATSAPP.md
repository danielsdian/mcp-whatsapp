# Importar o conector do WhatsApp

> **Concluído:** o conector foi importado em `connectors/whatsapp/`. Este procedimento fica como referência para importar outros repositórios com histórico.

Procedimento para trazer o conector do WhatsApp (ponte [whatsmeow](https://github.com/tulir/whatsmeow) em Go + servidor MCP em Python) para `connectors/whatsapp/` **com o histórico de commits**, sanitizado e convertido para o formato SHA-256 usado por este repositório.

Rode na máquina onde está o repositório original do WhatsApp. Nada aqui altera o repositório original: todo o trabalho é feito em cópias.

## Requisitos

- Git 2.29 ou superior (suporte a SHA-256): `git --version`.
- [git-filter-repo](https://github.com/newren/git-filter-repo): `sudo apt install git-filter-repo` (Ubuntu/Debian) ou `pipx install git-filter-repo`.
- Acesso de escrita a este repositório (chave SSH ou deploy key com escrita).

Nos exemplos, `ORIGEM` é a pasta do repositório original do WhatsApp e `/tmp/wa-*` são cópias temporárias.

## 1. Copiar e auditar

```bash
ORIGEM=/caminho/do/repositorio-whatsapp
git clone --no-local "$ORIGEM" /tmp/wa-trabalho
cd /tmp/wa-trabalho
git ls-files                      # o que está versionado
git log --all --stat | less       # o que já foi versionado em algum commit
```

Confira se **algum commit** contém (no conteúdo, no nome do arquivo ou na mensagem):

- **Sessão do WhatsApp e mensagens:** bancos `*.db`, `*.sqlite*`, pastas de dados, mídia baixada, QR codes, logs.
- **Segredos:** `.env`, tokens, segredos de URL, chaves.
- **Dados pessoais e do negócio:** números de telefone, nomes de pessoas ou empresas, domínios, IPs, caminhos de servidor, nomes de usuário.

Uma busca rápida em todo o histórico (ajuste os termos):

```bash
git log --all -p | grep -nEi '\+?55 ?\(?[0-9]{2}\)? ?9?[0-9]{4}-?[0-9]{4}|token|secret|senha|password|https?://' | less
```

## 2. Remover arquivos que nunca deveriam ter sido versionados

```bash
git filter-repo --force --invert-paths \
  --path-glob '*.db' --path-glob '*.sqlite' --path-glob '*.sqlite3' \
  --path-glob '*.env' --path .env \
  --path-glob '*.log'
# acrescente --path <arquivo-ou-pasta> para cada item sensível achado na auditoria
```

## 3. Substituir textos sensíveis e mover para `connectors/whatsapp/`

Crie um arquivo de substituições **fora do repositório** (ele contém os dados reais, então não o versione nem compartilhe). Uma regra por linha, `texto-real==>texto-genérico`:

```text
seu-dominio-real==>mcp.exemplo.com.br
nome-da-empresa==>Imobiliária Exemplo
/caminho/real/no/servidor==>/srv/mcp
regex:\+?55\s?\(?\d{2}\)?\s?9?\d{4}-?\d{4}==>+55 11 90000-0000
```

```bash
git filter-repo --force \
  --replace-text /tmp/substituicoes.txt \
  --replace-message /tmp/substituicoes.txt \
  --to-subdirectory-filter connectors/whatsapp
```

Repita a busca da etapa 1 e confira que não sobrou nada:

```bash
git log --all -p | grep -nEi 'termo-real-1|termo-real-2' || echo "limpo"
```

## 4. Converter de SHA-1 para SHA-256

Este repositório usa SHA-256 e não aceita push de um repositório SHA-1. A conversão reescreve os commits (os conteúdos e as mensagens ficam iguais; os identificadores mudam):

```bash
git init --object-format=sha256 -b main /tmp/wa-sha256
git -C /tmp/wa-trabalho fast-export --all --signed-tags=strip --tag-of-filtered-object=drop --reencode=yes \
  | git -C /tmp/wa-sha256 fast-import
git -C /tmp/wa-sha256 rev-parse --show-object-format   # deve mostrar sha256
git -C /tmp/wa-sha256 log --oneline --all
git -C /tmp/wa-sha256 fsck --strict
```

Assinaturas de commit (se houver) se perdem na conversão.

## 5. Juntar ao monorepo

```bash
git clone git@github.com:danielsdian/mcp-superlogica-imobiliarias.git /tmp/mcp-imobiliarias
cd /tmp/mcp-imobiliarias
git switch -c feat/conector-whatsapp
git fetch /tmp/wa-sha256 main:wa-importado     # troque main pelo branch do repositório original
git merge --allow-unrelated-histories --no-ff wa-importado \
  -m "feat(whatsapp): importar conector do WhatsApp com histórico"
git branch -D wa-importado
ls connectors/whatsapp
```

## 6. Adaptar ao padrão do repositório

No mesmo branch, antes do PR:

1. **README do conector** em `connectors/whatsapp/README.md`, no formato dos outros: ferramentas, variáveis, como vincular a conta, imagem Docker, segurança. Sem números, nomes ou domínios reais.
2. **Somente leitura e máscara:** confirmar que o MCP não expõe envio de mensagens e que CPF/CNPJ e dados bancários citados nas conversas são mascarados (as mesmas regras de [`AGENTS.md`](../AGENTS.md#2-regras-invioláveis)), com testes.
3. **Docker:** mover os Dockerfiles para `connectors/whatsapp/` (ou `docker/`) e incluir as imagens no workflow [`docker.yml`](../.github/workflows/docker.yml), com nomes `ghcr.io/danielsdian/mcp-superlogica-imobiliarias/whatsapp-bridge` e `.../whatsapp`.
4. **CI:** acrescentar em [`ci.yml`](../.github/workflows/ci.yml) um job com `go vet`/`go test` para a ponte e `pytest` (ou equivalente) para o MCP.
5. **Documentação:** atualizar o catálogo do [README](../README.md) (situação ✅), o [DOCKER.md](../DOCKER.md) (serviços da ponte e do MCP, volume persistente da sessão, que é o único dado guardado), o [`.env.example`](../.env.example), o [CHANGELOG](../CHANGELOG.md) e o [caso de segurança](../ASSURANCE_CASE.md) (a ponte guarda a sessão e as mensagens localmente, o que difere dos outros conectores).
6. **Validar:** `npm run lint:md`, testes do Go e do Python, e build das imagens.

## 7. Publicar

```bash
git push -u origin feat/conector-whatsapp
```

Abra o PR para `main` e faça o merge com **merge commit** (não use *squash* nem *rebase*), para que o histórico importado continue no repositório.

Depois do merge, apague as cópias temporárias e o arquivo de substituições:

```bash
rm -rf /tmp/wa-trabalho /tmp/wa-sha256 /tmp/mcp-imobiliarias /tmp/substituicoes.txt
```

O repositório original pode ser mantido como backup local até a imagem nova estar em produção.
