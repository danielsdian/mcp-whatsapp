# SPDX-License-Identifier: AGPL-3.0-only
# Servidor MCP somente leitura do WhatsApp (Streamable HTTP; stdio com WA_MCP_TRANSPORT=stdio), sobre o banco gravado pela ponte.
FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WA_MCP_BIND=0.0.0.0
WORKDIR /app
# Correções de segurança do Debian (ex.: login.defs/passwd 1:4.17.5-0+deb13u1) sem deixar cache do APT.
# Bumpe DEBIAN_UPGRADE_REV para invalidar o cache desta camada quando sair patch no Debian.
ARG DEBIAN_UPGRADE_REV=2026-12-20
RUN echo "Debian upgrade rev: ${DEBIAN_UPGRADE_REV}" \
  && apt-get update \
  && apt-get upgrade -y --no-install-recommends \
  && dpkg-query -W -f='${binary:Package} ${Version}\n' passwd login.defs \
  && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
# Versões e hashes fixos (gerados com uv pip compile a partir de requirements.in).
# Depois de instalar, pip, setuptools, wheel e ensurepip saem da imagem: não servem em execução e
# traziam CVEs (setuptools 70.3.0: CVE-2025-47273, CVE-2026-59890, GHSA-xmj3-9gf7-h52w). O build falha se algum voltar.
RUN pip install --no-cache-dir --require-hashes --no-deps --only-binary :all: -r requirements.txt \
  && pip uninstall -y pip setuptools wheel pkg_resources \
  && rm -rf /usr/local/lib/python3*/ensurepip /usr/local/bin/pip* /usr/local/bin/wheel \
    /usr/local/lib/python3*/site-packages/pip* /usr/local/lib/python3*/site-packages/setuptools* \
    /usr/local/lib/python3*/site-packages/pkg_resources /usr/local/lib/python3*/site-packages/wheel* \
    /usr/local/lib/python3*/site-packages/_distutils_hack /usr/local/lib/python3*/site-packages/distutils-precedence.pth \
  && python -c "import importlib.util as u; r = [m for m in ('pip', 'setuptools', 'pkg_resources', 'wheel', 'ensurepip') if u.find_spec(m)]; assert not r, r"
COPY app.py banco.py config.py ferramentas_audios.py ferramentas_consulta.py ferramentas_contatos.py ferramentas_midias.py ferramentas_pendencias.py mascara.py oauth.py saidas.py saude.py server.py telefone.py versao.py ./
# Usuário sem privilégios; o banco é montado só para leitura.
USER 10001
EXPOSE 8765
# GET /healthz em 127.0.0.1 pela biblioteca padrão (sem curl na imagem); a porta vem de WA_MCP_PORT.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD ["python", "saude.py"]
CMD ["python", "server.py"]
