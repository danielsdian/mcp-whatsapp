# SPDX-License-Identifier: AGPL-3.0-only
# Servidor MCP somente leitura do WhatsApp (Streamable HTTP), sobre o banco gravado pela ponte.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WA_MCP_BIND=0.0.0.0
WORKDIR /app
COPY requirements.txt .
# Versões e hashes fixos (gerados com uv pip compile a partir de requirements.in).
RUN pip install --no-cache-dir --require-hashes --no-deps -r requirements.txt
COPY server.py mascara.py telefone.py ./
# Usuário sem privilégios; o banco é montado só para leitura.
USER 10001
EXPOSE 8765
CMD ["python", "server.py"]
