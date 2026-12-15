#!/bin/bash -eu
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

go get github.com/AdamKorcz/go-118-fuzz-build/testing
compile_native_go_fuzzer . FuzzDescribe fuzz_describe
