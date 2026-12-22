#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
# Confere o sign-off (DCO) de commits. Uso: `conferir-dco.sh <base> <head>`.
#
# Modo padrão (PR): cada commit sem merge precisa de `Signed-off-by: Nome <email>` com o e-mail do
# autor ou de quem commitou. Sign-off em nome de IA não vale: o DCO é uma declaração de uma pessoa.
# Autorização do mantenedor: em `.github/dco-autorizados.txt` (lida da BASE do PR, nunca do PR) ficam
# as pessoas que autorizaram agentes de IA a assinar em nome delas. Num commit com `Co-Authored-By`
# de IA, esse sign-off vale mesmo com outro e-mail de autor, mas só se o PR for de branch deste
# repositório (DCO_PR_MESMO_REPO=1): PR de fork nunca herda a autorização.
# Modo DCO_MODO=presenca (push na main): só exige uma linha `Signed-off-by:` de pessoa em qualquer
# ponto da mensagem do commit de squash (o GitHub põe o `Co-authored-by` em parágrafo à parte).
# Isenção: DCO_PR_DE_BOT=1, definido pelo workflow só quando o AUTOR DO PR é o dependabot[bot]
# (nunca pelo e-mail do commit, que qualquer um pode forjar). Veja CONTRIBUTING.md.
set -euo pipefail

base=${1:?uso: conferir-dco.sh <base> <head>}
head=${2:?uso: conferir-dco.sh <base> <head>}

if [[ "${DCO_PR_DE_BOT:-}" == "1" ]]; then
  echo "PR do Dependabot: isento do DCO (nenhuma pessoa assina; o mantenedor aprova o merge)."
  exit 0
fi

# Nomes e domínios de assistentes de IA, cujo sign-off é recusado.
ia='@anthropic\.com>|@openai\.com>|copilot|\bclaude\b|\bcodex\b|\bgemini\b|\bcursor\b'

autorizados=""
if [[ "${DCO_PR_MESMO_REPO:-}" == "1" ]]; then
  autorizados=$(git show "$base:.github/dco-autorizados.txt" 2>/dev/null | grep -v '^[[:space:]]*#' | cut -d'|' -f1 | tr -d ' ' | sed '/^$/d' || true)
fi

falhas=0
while read -r sha; do
  [[ -n "$sha" ]] || continue
  autor=$(git log -1 --format='%ae' "$sha")
  commitador=$(git log -1 --format='%ce' "$sha")
  assinaturas=$(git log -1 --format='%(trailers:key=Signed-off-by,valueonly,unfold)' "$sha" | sed '/^$/d')
  pessoas=$(printf '%s\n' "$assinaturas" | grep -Eiv "$ia" | sed '/^$/d' || true)
  coautor_ia=$(git log -1 --format='%(trailers:key=Co-Authored-By,valueonly,unfold)' "$sha" | grep -Ei "$ia" || true)
  if [[ "${DCO_MODO:-}" == "presenca" ]]; then
    assinaturas=$(git log -1 --format=%B "$sha" | grep -E '^Signed-off-by: ' | sed 's/^Signed-off-by: //' || true)
    pessoas=$(printf '%s\n' "$assinaturas" | grep -Eiv "$ia" | sed '/^$/d' || true)
  fi
  if [[ -z "$assinaturas" ]]; then
    echo "::error::Commit ${sha:0:12} sem Signed-off-by (use git commit -s)."
    falhas=$((falhas + 1)); continue
  fi
  if [[ -z "$pessoas" ]]; then
    echo "::error::Commit ${sha:0:12}: o Signed-off-by é de uma IA; o DCO precisa ser de uma pessoa."
    falhas=$((falhas + 1)); continue
  fi
  if [[ "${DCO_MODO:-}" != "presenca" && -n "$coautor_ia" && -n "$autorizados" ]]; then
    ok_aut=""
    while read -r email; do
      printf '%s\n' "$pessoas" | grep -Fiq "<$email>" && ok_aut=1
    done <<< "$autorizados"
    if [[ -n "$ok_aut" ]]; then continue; fi
  fi
  if [[ "${DCO_MODO:-}" != "presenca" ]] && ! printf '%s\n' "$pessoas" | grep -Fiq -e "<$autor>" -e "<$commitador>"; then
    echo "::error::Commit ${sha:0:12}: o Signed-off-by precisa ter o e-mail do autor ($autor) ou de quem commitou ($commitador)."
    falhas=$((falhas + 1))
  fi
done < <(git rev-list --no-merges "$base..$head")

if [[ "$falhas" -gt 0 ]]; then
  echo "$falhas commit(s) sem DCO válido. Para corrigir: git rebase --signoff <base> (com a identidade da pessoa que assina)." >&2
  exit 1
fi
echo "DCO ok."
