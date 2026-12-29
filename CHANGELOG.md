# Changelog

## [0.12.6](https://github.com/danielsdian/mcp-whatsapp/compare/v0.12.5...v0.12.6) (2026-12-29)


### Corrigido

* **mcp:** ajustar três descrições apontadas pelo TDQS do Glama ([#64](https://github.com/danielsdian/mcp-whatsapp/issues/64)) ([4778e73](https://github.com/danielsdian/mcp-whatsapp/commit/4778e73081eb69a06bed5b90fc78c69a69912bd1))

## [0.12.5](https://github.com/danielsdian/mcp-whatsapp/compare/v0.12.4...v0.12.5) (2026-12-29)


### Corrigido

* **mcp:** descrições em frases inteiras e parágrafos curtos (TDQS) ([#59](https://github.com/danielsdian/mcp-whatsapp/issues/59)) ([aff6b58](https://github.com/danielsdian/mcp-whatsapp/commit/aff6b58d283a8aa3c16400005f47ace8132111fb))
* **mcp:** descrições em parágrafos curtos e sem começar por nome de parâmetro (TDQS) ([aff6b58](https://github.com/danielsdian/mcp-whatsapp/commit/aff6b58d283a8aa3c16400005f47ace8132111fb))


### Dependências

* bump mcp from 2.4.0 to 2.4.1 in /mcp ([#62](https://github.com/danielsdian/mcp-whatsapp/issues/62)) ([f93eb8a](https://github.com/danielsdian/mcp-whatsapp/commit/f93eb8ad20754e24029e07420c50cd0c6405cc4a))
* bump python from `614f360` to `0f67aa5` in /mcp ([#60](https://github.com/danielsdian/mcp-whatsapp/issues/60)) ([50e01ad](https://github.com/danielsdian/mcp-whatsapp/commit/50e01adfc4dc19a3f40c14722ebe7235f81ade99))

## [0.12.4](https://github.com/danielsdian/mcp-whatsapp/compare/v0.12.3...v0.12.4) (2026-12-29)


### Corrigido

* **mcp:** servir as descrições sem quebra no meio das frases ([#57](https://github.com/danielsdian/mcp-whatsapp/issues/57)) ([03c8595](https://github.com/danielsdian/mcp-whatsapp/commit/03c8595a5525d89e95cf2c41f20309595f5de81b))

## [0.12.3](https://github.com/danielsdian/mcp-whatsapp/compare/v0.12.2...v0.12.3) (2026-12-29)


### Corrigido

* **mcp:** explicar limites e ordem nas descrições (TDQS) ([#55](https://github.com/danielsdian/mcp-whatsapp/issues/55)) ([ae6388c](https://github.com/danielsdian/mcp-whatsapp/commit/ae6388cfb9b5d276dec788115dfb08f9863f1377))

## [0.12.2](https://github.com/danielsdian/mcp-whatsapp/compare/v0.12.1...v0.12.2) (2026-12-29)


### Corrigido

* **mcp:** detalhar parâmetros nas descrições (TDQS) ([#53](https://github.com/danielsdian/mcp-whatsapp/issues/53)) ([5a0ca95](https://github.com/danielsdian/mcp-whatsapp/commit/5a0ca95d987b09e9cb3f62d258a0fc5f03830661))

## [0.12.1](https://github.com/danielsdian/mcp-whatsapp/compare/v0.12.0...v0.12.1) (2026-12-28)


### Corrigido

* **mcp:** melhorar descrições das ferramentas (TDQS) ([#49](https://github.com/danielsdian/mcp-whatsapp/issues/49)) ([9bafe75](https://github.com/danielsdian/mcp-whatsapp/commit/9bafe757a16764bdf7a8a58d3e627f7b8fe5291e))

## [0.12.0](https://github.com/danielsdian/mcp-whatsapp/compare/v0.11.0...v0.12.0) (2026-12-28)


### Adicionado

* baixar fotos, documentos e vídeos e entregar ao Claude (ver_midia) ([#47](https://github.com/danielsdian/mcp-whatsapp/issues/47)) ([6cb0f69](https://github.com/danielsdian/mcp-whatsapp/commit/6cb0f6987a46c6e8a015b3d998776d853a1bbf3f))

## [0.11.0](https://github.com/danielsdian/mcp-whatsapp/compare/v0.10.2...v0.11.0) (2026-12-27)


### ⚠ BREAKING CHANGES

* quem está em MCP_OAUTH_USUARIOS por e-mail precisa de um access token com email_verified: true; o acesso pelo sub não muda.

### Corrigido

* exigir email_verified para liberar usuário pelo e-mail no OAuth ([#43](https://github.com/danielsdian/mcp-whatsapp/issues/43)) ([c62a7af](https://github.com/danielsdian/mcp-whatsapp/commit/c62a7afd801925d6eda9ba0f41e35c5e318b794d))

## [0.10.2](https://github.com/danielsdian/mcp-whatsapp/compare/v0.10.1...v0.10.2) (2026-12-24)


### Corrigido

* **ponte:** compila com Go 1.27.5 e adiciona govulncheck, zizmor e Trivy semanal ([#35](https://github.com/danielsdian/mcp-whatsapp/issues/35)) ([011af85](https://github.com/danielsdian/mcp-whatsapp/commit/011af8543999b34cba2aed3001b4de594c133251))


### Dependências

* bump debian from `353279d` to `faa19aa` in /docker ([#37](https://github.com/danielsdian/mcp-whatsapp/issues/37)) ([e8fe8bd](https://github.com/danielsdian/mcp-whatsapp/commit/e8fe8bdf099e095b6e5ee21e87d739ea890af852))

## [0.10.1](https://github.com/danielsdian/mcp-whatsapp/compare/v0.10.0...v0.10.1) (2026-12-23)


### Corrigido

* **mcp:** não mascara código de energia como CPF ([#31](https://github.com/danielsdian/mcp-whatsapp/issues/31)) ([0e453ac](https://github.com/danielsdian/mcp-whatsapp/commit/0e453acb81b16b4169d9ead0bb4e121ca1d5d2a5))

## [0.10.0](https://github.com/danielsdian/mcp-whatsapp/compare/v0.9.1...v0.10.0) (2026-12-22)


### ⚠ BREAKING CHANGES

* **mcp:** conversas_sem_resposta agora é listar_conversas_sem_resposta e mensagens_recentes agora é listar_mensagens_recentes. Prompts e automações que chamam os nomes antigos precisam ser atualizados.

### Adicionado

* **mcp:** grupos e envio explicados, nomes com verbo (rodada 4 do Glama) ([#26](https://github.com/danielsdian/mcp-whatsapp/issues/26)) ([144a1d5](https://github.com/danielsdian/mcp-whatsapp/commit/144a1d5f3af4ec1117036ef3c9c1a81036f16656))

## [0.9.1](https://github.com/danielsdian/mcp-whatsapp/compare/v0.9.0...v0.9.1) (2026-12-22)


### Corrigido

* **mcp:** explicar horas e limite em mensagens_recentes (rodada 3 do Glama) ([#24](https://github.com/danielsdian/mcp-whatsapp/issues/24)) ([7692e36](https://github.com/danielsdian/mcp-whatsapp/commit/7692e366a38c350082a98d5c4c7b068a2932ac8f))

## [0.9.0](https://github.com/danielsdian/mcp-whatsapp/compare/v0.8.3...v0.9.0) (2026-12-22)


### Adicionado

* ícone da extensão .mcpb e banner de social preview ([#21](https://github.com/danielsdian/mcp-whatsapp/issues/21)) ([d1449f7](https://github.com/danielsdian/mcp-whatsapp/commit/d1449f758dcb3ac309b86be7e7070252a5013777))


### Corrigido

* parâmetros explicados nas descrições ([#20](https://github.com/danielsdian/mcp-whatsapp/issues/20)) ([4328375](https://github.com/danielsdian/mcp-whatsapp/commit/432837521d8fe9f5f42be173a400c5cca138dce8))
* parâmetros explicados nas descrições do WhatsApp ([4328375](https://github.com/danielsdian/mcp-whatsapp/commit/432837521d8fe9f5f42be173a400c5cca138dce8))

## [0.8.3](https://github.com/danielsdian/mcp-whatsapp/compare/v0.8.2...v0.8.3) (2026-12-22)


### Corrigido

* descrições revisadas pela avaliação do Glama ([#18](https://github.com/danielsdian/mcp-whatsapp/issues/18)) ([70f4977](https://github.com/danielsdian/mcp-whatsapp/commit/70f497792c9aada471cc63633b68a7abfdd52fe9))

## [0.8.2](https://github.com/danielsdian/mcp-whatsapp/compare/v0.8.1...v0.8.2) (2026-12-22)


### Corrigido

* **mcp:** anuncia a versão do conector no handshake MCP ([#15](https://github.com/danielsdian/mcp-whatsapp/issues/15)) ([b16dd1e](https://github.com/danielsdian/mcp-whatsapp/commit/b16dd1e6509c1e410bff164d657c676b9ccada81))

## [0.8.1](https://github.com/danielsdian/mcp-whatsapp/compare/v0.8.0...v0.8.1) (2026-12-22)


### Dependências

* bump mcp from 2.3.0 to 2.4.0 in /mcp ([#3](https://github.com/danielsdian/mcp-whatsapp/issues/3)) ([b32affd](https://github.com/danielsdian/mcp-whatsapp/commit/b32affdbbf18b4d9ef8be6caaeec1ae571ef6399))
* bump ruff from 0.17.7 to 0.17.8 in /mcp ([#2](https://github.com/danielsdian/mcp-whatsapp/issues/2)) ([6c24c22](https://github.com/danielsdian/mcp-whatsapp/commit/6c24c225a2a846eb5463c6b2256b0cffb78ce28b))

## [0.8.0](https://github.com/danielsdian/mcp-superlogica-imobiliarias/compare/whatsapp-v0.7.5...whatsapp-v0.8.0) (2026-12-22)


### Adicionado

* **whatsapp:** healthcheck nas imagens da ponte, do MCP e do whisper ([#213](https://github.com/danielsdian/mcp-superlogica-imobiliarias/issues/213)) ([186288e](https://github.com/danielsdian/mcp-superlogica-imobiliarias/commit/186288ee2e0bc69de096673f103779f7078890a2ea76e6051c020ffd4fea2641))
* **whatsapp:** outputSchema e structuredContent nas nove ferramentas ([#211](https://github.com/danielsdian/mcp-superlogica-imobiliarias/issues/211)) ([8432451](https://github.com/danielsdian/mcp-superlogica-imobiliarias/commit/8432451664baa64456bd9b3031bb38542bdc07ef7b5d0d5d20c2495c0d7fb702))

## [0.7.5](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.7.4...whatsapp-v0.7.5) (2026-12-21)


### Corrigido

* **whatsapp:** compila a ponte na release sem o builder_go_slsa3 ([#202](https://github.com/danielsdian/mcp-imobiliarias/issues/202)) ([a09dfd6](https://github.com/danielsdian/mcp-imobiliarias/commit/a09dfd67c3985c8d24d6615b703b4a0696a308d3130387f892053ff3e8100678))

## [0.7.4](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.7.3...whatsapp-v0.7.4) (2026-12-20)


### Dependências

* bump ruff from 0.16.9 to 0.17.7 in /connectors/whatsapp/mcp ([#192](https://github.com/danielsdian/mcp-imobiliarias/issues/192)) ([b712c19](https://github.com/danielsdian/mcp-imobiliarias/commit/b712c194d64df6692da436ec4f4ee88955bfc625597be74860cf95ad17e22e95))
* **docker:** atualiza digests de python, debian, golang e invalida cache do apt/apk ([#194](https://github.com/danielsdian/mcp-imobiliarias/issues/194)) ([e8a1808](https://github.com/danielsdian/mcp-imobiliarias/commit/e8a180839e0265722516e1522b367a0699bc9a347a3e6983755307a28f537472))

## [0.7.3](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.7.2...whatsapp-v0.7.3) (2026-12-18)


### Corrigido

* **docker:** invalida cache do apt-get upgrade no whatsapp-mcp ([#178](https://github.com/danielsdian/mcp-imobiliarias/issues/178)) ([25dc8dd](https://github.com/danielsdian/mcp-imobiliarias/commit/25dc8dde9a07801e28b1b5ec2a3d890b1b2ca37fa6e8a019823c8bca52ccc526))

## [0.7.2](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.7.1...whatsapp-v0.7.2) (2026-12-18)


### Corrigido

* **whatsapp:** republica release como imutável e com attestation ([#173](https://github.com/danielsdian/mcp-imobiliarias/issues/173)) ([7936360](https://github.com/danielsdian/mcp-imobiliarias/commit/7936360393f1469001407d08af2355c6d7a294bacb941a94474364cf4cdaa5ed))

## [0.7.1](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.7.0...whatsapp-v0.7.1) (2026-12-16)


### Corrigido

* **whatsapp:** ferramentas com esquema descrito, sem resposta duplicada e recentes sem corte errado ([#159](https://github.com/danielsdian/mcp-imobiliarias/issues/159)) ([fa5e559](https://github.com/danielsdian/mcp-imobiliarias/commit/fa5e5590b181ce9141e60d06b8ca9f4a85fe16377d820094cc9b743ff60b2717))

## [0.7.0](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.6.3...whatsapp-v0.7.0) (2026-12-14)


### Adicionado

* **whatsapp:** imagens versionadas com atestado Sigstore de proveniência ([#99](https://github.com/danielsdian/mcp-imobiliarias/issues/99)) ([4fd9995](https://github.com/danielsdian/mcp-imobiliarias/commit/4fd9995586da996cb6f076c9c854a8628869831dbecf1b93c9fa5d7874139fbd))

## [0.6.3](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.6.2...whatsapp-v0.6.3) (2026-12-14)


### Corrigido

* **core:** mascara o CNPJ alfanumérico em texto livre e em campos de documento ([#79](https://github.com/danielsdian/mcp-imobiliarias/issues/79)) ([549e5a3](https://github.com/danielsdian/mcp-imobiliarias/commit/549e5a3c7e469b5dc013ed6be15519899415b5542fcb3a70fc150c3d2d327bbf))

## [0.6.2](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.6.1...whatsapp-v0.6.2) (2026-12-14)


### Corrigido

* **whatsapp:** tira pip, setuptools, wheel e ensurepip da imagem do MCP ([#59](https://github.com/danielsdian/mcp-imobiliarias/issues/59)) ([98d023d](https://github.com/danielsdian/mcp-imobiliarias/commit/98d023db563814f002b65a575663d9ea2e7934ac1658f0fb0dffb06bf6fcf35a))

## [0.6.1](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.6.0...whatsapp-v0.6.1) (2026-12-14)


### Corrigido

* **core:** tira o emissor OAuth do log, VERSION 0.5.0, hash sem chaves undefined e telefones 0800 ([003df60](https://github.com/danielsdian/mcp-imobiliarias/commit/003df603a2f48528df8c585bfc70f078345205ee4ef216ad1aee9271e5b5bfd3))
* **google:** valida nome, resposta não JSON e documenta a escrita ([003df60](https://github.com/danielsdian/mcp-imobiliarias/commit/003df603a2f48528df8c585bfc70f078345205ee4ef216ad1aee9271e5b5bfd3))
* **whatsapp:** corrige CVEs das imagens (setuptools, apt) e tira o npm da imagem Node ([003df60](https://github.com/danielsdian/mcp-imobiliarias/commit/003df603a2f48528df8c585bfc70f078345205ee4ef216ad1aee9271e5b5bfd3))

## [0.6.0](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.5.0...whatsapp-v0.6.0) (2026-12-14)


### Adicionado

* limite de chamadas por usuário no HTTP e OAuth 2.1 no MCP do WhatsApp ([#48](https://github.com/danielsdian/mcp-imobiliarias/issues/48)) ([8ff5abe](https://github.com/danielsdian/mcp-imobiliarias/commit/8ff5abee5627c1b5658913566249104031fbb2acd019960ddb1378fd6780164d))
* **whatsapp:** extensão .mcpb do Claude Desktop e ponte compilada nas releases ([#50](https://github.com/danielsdian/mcp-imobiliarias/issues/50)) ([dfc129e](https://github.com/danielsdian/mcp-imobiliarias/commit/dfc129ef095a87444423d2077168fc9057df329424174a02c18ad5ee51a4250d))

## [0.5.0](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.4.0...whatsapp-v0.5.0) (2026-12-14)


### Adicionado

* **whatsapp:** transcrição de áudios longos na ponte e espera proporcional ([#46](https://github.com/danielsdian/mcp-imobiliarias/issues/46)) ([5c59b35](https://github.com/danielsdian/mcp-imobiliarias/commit/5c59b35f9079a4b77f85733bb6ca1412a36a3f94ff78cbf7ede386d68a5a652f))

## [0.4.0](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.3.0...whatsapp-v0.4.0) (2026-12-14)


### Adicionado

* **whatsapp:** modo local (stdio) e transcrição de áudios ([#42](https://github.com/danielsdian/mcp-imobiliarias/issues/42)) ([923e26d](https://github.com/danielsdian/mcp-imobiliarias/commit/923e26de23430b964842bb2af8513c8dab5e7908524b5693639edb6f451d5460))

## [0.3.0](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.2.0...whatsapp-v0.3.0) (2026-12-14)


### ⚠ BREAKING CHANGES

* **erp:** listar_proprietarios, listar_inquilinos, listar_fiadores e listar_corretores viram listar_pessoas com papel; listar_cidades e listar_bairros viram listar_cidades_bairros com tipo; listar_despesas_imoveis_vagos_detalhado vira listar_despesas_imoveis_vagos com detalhado; listar_clientes_inadimplentes e listar_clientes_adimplentes viram listar_clientes_por_situacao com situacao.

### Adicionado

* **erp:** economia de tokens nas ferramentas e nas regras para agentes ([#36](https://github.com/danielsdian/mcp-imobiliarias/issues/36)) ([f99860b](https://github.com/danielsdian/mcp-imobiliarias/commit/f99860b2a104e3e8edcc5a520c3c57577a9ed0979362084db5a6d36ad900caf9))

## [0.2.0](https://github.com/danielsdian/mcp-imobiliarias/compare/whatsapp-v0.1.0...whatsapp-v0.2.0) (2026-12-14)


### Adicionado

* **whatsapp:** busca por telefone em E.164 e SDK MCP 2.x ([#25](https://github.com/danielsdian/mcp-imobiliarias/issues/25)) ([85ea7f0](https://github.com/danielsdian/mcp-imobiliarias/commit/85ea7f00a9af8b587d52dfa93fcf1b0d9e78ece82978dd02b5619791b64aa1d9))


### Dependências

* SDK MCP 2.x no TypeScript, Python 3.15, Go 1.27 e distroless debian13 ([#34](https://github.com/danielsdian/mcp-imobiliarias/issues/34)) ([c6722d7](https://github.com/danielsdian/mcp-imobiliarias/commit/c6722d79f8998a94c4b04c08a141827066afd62d9e00836b975508a48d1fe122))

## 0.1.0 (2026-12-13)


### Adicionado

* **whatsapp:** adaptar ao padrão do repositório ([84042ae](https://github.com/danielsdian/mcp-imobiliarias/commit/84042aea78b5a1fbd7e2d87d72d6b85f734baffeee2c77ba57c7ead9e3b65093))
* **whatsapp:** importar conector do WhatsApp com histórico ([a660882](https://github.com/danielsdian/mcp-imobiliarias/commit/a660882cb93983d51b1b25be3bd8454bed3ff8c561c5900eb8569ae110a6b44a))


### Corrigido

* **ci:** fixar dependências por digest e hash (Scorecard) ([#12](https://github.com/danielsdian/mcp-imobiliarias/issues/12)) ([326263c](https://github.com/danielsdian/mcp-imobiliarias/commit/326263cdd2e6c8902837903a4c1591fab13cd3617861d4c996cad91a6a154533))


### Dependências

* Bump python in /connectors/whatsapp/mcp ([#9](https://github.com/danielsdian/mcp-imobiliarias/issues/9)) ([e6402cd](https://github.com/danielsdian/mcp-imobiliarias/commit/e6402cdb6080c625a18b5359a74f794c096cf9984e962c88d0019bde8f799697))
* Update mcp requirement in /connectors/whatsapp/mcp ([#11](https://github.com/danielsdian/mcp-imobiliarias/issues/11)) ([d36a589](https://github.com/danielsdian/mcp-imobiliarias/commit/d36a58982e27b66165d4d9e4d981e5f9fe50dc7ef731cb124df973c122c8c7ee))
* Update pytest requirement in /connectors/whatsapp/mcp ([#10](https://github.com/danielsdian/mcp-imobiliarias/issues/10)) ([647877e](https://github.com/danielsdian/mcp-imobiliarias/commit/647877ef04edbbec70b28b454ac21e4fb3c1e2a768e540de38689bb8d5e42755))

## Changelog do conector `whatsapp`

Gerado pelo [release-please](https://github.com/googleapis/release-please) a partir dos commits no padrão [Conventional Commits](https://www.conventionalcommits.org/pt-br/). Não edite à mão. O histórico anterior às releases por conector está no [CHANGELOG do mcp-superlogica-imobiliarias](https://github.com/danielsdian/mcp-superlogica-imobiliarias/blob/main/CHANGELOG.md).
