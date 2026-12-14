# SPDX-License-Identifier: AGPL-3.0-only
# Servidor MCP somente leitura do WhatsApp (Streamable HTTP; stdio com WA_MCP_TRANSPORT=stdio), sobre o banco gravado pela ponte.
FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WA_MCP_BIND=0.0.0.0
WORKDIR /app
COPY requirements.txt .
# Versões e hashes fixos (gerados com uv pip compile a partir de requirements.in).
RUN pip install --no-cache-dir --require-hashes --no-deps -r requirements.txt
COPY app.py banco.py config.py ferramentas_audios.py ferramentas_consulta.py ferramentas_contatos.py ferramentas_pendencias.py mascara.py oauth.py server.py telefone.py ./
# Usuário sem privilégios; o banco é montado só para leitura.
USER 10001
EXPOSE 8765
CMD ["python", "server.py"]
