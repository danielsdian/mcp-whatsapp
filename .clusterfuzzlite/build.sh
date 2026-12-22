#!/bin/bash -eu
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

cd "$SRC/mcp-imobiliarias/connectors/whatsapp/bridge"

# A ponte é um executável (package main), e o compile_native_go_fuzzer do OSS-Fuzz
# importa o pacote do fuzzer pelo caminho do módulo, o que um package main não permite
# ("mismatched import path, have main"). Aqui, só na cópia de dentro do contêiner de
# build, o pacote vira uma biblioteca comum; func main() passa a ser uma função como
# outra qualquer e o FuzzDescribe compila sem mudar o código da ponte no repositório.
sed -i 's/^package main$/package bridge/' -- *.go

go get github.com/AdamKorcz/go-118-fuzz-build/testing@v0.0.0-20250520111509-a70c2aa677fa
compile_native_go_fuzzer . FuzzDescribe fuzz_describe
