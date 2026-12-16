#!/bin/bash -eu
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

cd "$SRC/mcp-imobiliarias/connectors/whatsapp/bridge"
go get github.com/AdamKorcz/go-118-fuzz-build/testing@v0.0.0-20240423180207-1d179923a9b3
compile_native_go_fuzzer . FuzzDescribe fuzz_describe
