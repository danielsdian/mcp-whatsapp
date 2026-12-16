# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
FROM gcr.io/oss-fuzz-base/base-builder-go@sha256:637006806544485983266d85ac381017d622521e489ec27acd81bb8a0574f99c
COPY connectors/whatsapp/bridge $SRC/mcp-imobiliarias/connectors/whatsapp/bridge
WORKDIR $SRC/mcp-imobiliarias/connectors/whatsapp/bridge
COPY .clusterfuzzlite/build.sh $SRC/
