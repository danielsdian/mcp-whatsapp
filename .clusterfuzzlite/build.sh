#!/bin/bash -eu
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

cd "$SRC/mcp-imobiliarias/connectors/whatsapp/bridge"
go get github.com/AdamKorcz/go-118-fuzz-build/testing@v0.0.0-20250520111509-a70c2aa677fa
compile_native_go_fuzzer . FuzzDescribe fuzz_describe
