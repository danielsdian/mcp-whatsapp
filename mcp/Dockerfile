# SPDX-License-Identifier: AGPL-3.0-only
# Servidor MCP somente leitura do WhatsApp (Streamable HTTP), sobre o banco gravado pela ponte.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WA_MCP_BIND=0.0.0.0
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt tzdata
COPY server.py mascara.py ./
# Usuário sem privilégios; o banco é montado só para leitura.
USER 10001
EXPOSE 8765
CMD ["python", "server.py"]
