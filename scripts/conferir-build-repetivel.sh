#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
# Compila os pacotes .mcpb duas vezes do zero (dois clones do mesmo commit, em pastas diferentes,
# cada um com `npm ci` próprio) e compara os SHA-256. Falha se algum pacote diferir.
# Uso: scripts/conferir-build-repetivel.sh [conector...]   (padrão: todos; exige uv para o WhatsApp)
set -euo pipefail

raiz=$(git rev-parse --show-toplevel)
commit=$(git -C "$raiz" rev-parse HEAD)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

for n in a b; do
  # Pasta de nome diferente em cada rodada: o resultado também não pode depender do caminho.
  mkdir -p "$tmp/$n/projeto-$n"
  git clone --quiet --no-hardlinks "$raiz" "$tmp/$n/projeto-$n"
  git -C "$tmp/$n/projeto-$n" checkout --quiet "$commit"
  (cd "$tmp/$n/projeto-$n" && npm ci --ignore-scripts --silent && npm run mcpb --silent -- "$@" >/dev/null)
  (cd "$tmp/$n/projeto-$n/dist-mcpb" && sha256sum -- *.mcpb | sort -k2) > "$tmp/$n.sha256"
done

echo "Primeira compilação:"; cat "$tmp/a.sha256"
echo "Segunda compilação:"; cat "$tmp/b.sha256"
if ! diff -u "$tmp/a.sha256" "$tmp/b.sha256"; then
  echo "::error::Os pacotes .mcpb diferem entre duas compilações do mesmo commit." >&2
  exit 1
fi
echo "Build repetível: os SHA-256 coincidem."
