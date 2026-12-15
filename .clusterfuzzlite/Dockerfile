# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
FROM gcr.io/oss-fuzz-base/base-builder-go
COPY . $SRC/mcp-imobiliarias
WORKDIR $SRC/mcp-imobiliarias/connectors/whatsapp/bridge
COPY .clusterfuzzlite/build.sh $SRC/
