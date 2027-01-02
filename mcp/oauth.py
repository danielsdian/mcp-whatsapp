# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""
OAuth 2.1 do servidor remoto, no mesmo modelo dos conectores Node (packages/core/src/oauth.ts).

O MCP é só *resource server*: login, consentimento e emissão de tokens ficam num provedor externo
(Auth0, Keycloak, Authentik...). Aqui o access token (JWT) é conferido pela chave pública do
provedor (JWKS): emissor, audiência (a URL pública do conector), validade, `sub` e algoritmo
assimétrico. Depois, só passa quem está em MCP_OAUTH_USUARIOS
(pelo `sub`, ou pelo e-mail com `email_verified: true`). Nada é guardado além da chave pública.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

import anyio
import jwt
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings

ALGORITMOS = ["RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512", "EdDSA"]


@dataclass(frozen=True)
class OAuthConfig:
    """Configuração do OAuth lida das variáveis MCP_OAUTH_*."""

    recurso: str  # URL pública do endpoint MCP, como vai no Claude
    emissor: str  # issuer, comparado como texto exato com o claim iss
    audiencia: str
    usuarios: tuple[str, ...]  # sub ou e-mail, em minúsculas
    escopos: tuple[str, ...] = ()
    jwks_url: str | None = None
    host: str = field(init=False, default="")

    def __post_init__(self) -> None:
        """Deriva o host do recurso, usado na lista de hosts permitidos."""
        object.__setattr__(self, "host", urlparse(self.recurso).netloc)


def _lista(bruto: str | None) -> tuple[str, ...]:
    return tuple(s for s in re.split(r"[\s,]+", bruto or "") if s)


def _https(nome: str, valor: str) -> str:
    if urlparse(valor).scheme != "https" or not urlparse(valor).netloc:
        raise ValueError(f"{nome} deve ser uma URL HTTPS.")
    return valor


def carregar_oauth(env: dict[str, str] | Any) -> OAuthConfig | None:
    """Lê MCP_OAUTH_* e MCP_URL_PUBLICA. Sem MCP_OAUTH_EMISSOR, devolve None (OAuth desligado)."""
    emissor = (env.get("MCP_OAUTH_EMISSOR") or "").strip()
    if not emissor:
        return None
    publica = (env.get("MCP_URL_PUBLICA") or "").strip()
    if not publica:
        raise ValueError(
            "Com MCP_OAUTH_EMISSOR, defina MCP_URL_PUBLICA (a URL do conector no Claude, terminada em /mcp)."
        )
    usuarios = tuple(u.lower() for u in _lista(env.get("MCP_OAUTH_USUARIOS")))
    if not usuarios:
        raise ValueError("Com MCP_OAUTH_EMISSOR, defina MCP_OAUTH_USUARIOS (sub ou e-mail de quem pode usar).")
    jwks = (env.get("MCP_OAUTH_JWKS_URL") or "").strip()
    return OAuthConfig(
        recurso=_https("MCP_URL_PUBLICA", publica),
        emissor=_https("MCP_OAUTH_EMISSOR", emissor),
        audiencia=(env.get("MCP_OAUTH_AUDIENCIA") or "").strip() or publica,
        usuarios=usuarios,
        escopos=_lista(env.get("MCP_OAUTH_ESCOPOS")),
        jwks_url=_https("MCP_OAUTH_JWKS_URL", jwks) if jwks else None,
    )


class _SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: ANN002, ANN003
        return None


def _get_json(url: str, timeout: float = 10) -> dict[str, Any]:
    abridor = urllib.request.build_opener(_SemRedirecionamento)
    with abridor.open(urllib.request.Request(url, method="GET"), timeout=timeout) as resp:
        return json.loads(resp.read(1_000_000))


def descobrir_jwks(emissor: str, get_json=_get_json) -> str:
    """jwks_uri dos metadados do emissor (OpenID Connect, depois RFC 8414). Só GET, sem redirecionamento."""
    base = emissor.rstrip("/")
    for caminho in ("/.well-known/openid-configuration", "/.well-known/oauth-authorization-server"):
        try:
            uri = get_json(base + caminho).get("jwks_uri")
        except Exception:  # noqa: BLE001  # nosec B112 (tenta o próximo documento)
            continue
        if isinstance(uri, str):
            return _https("jwks_uri do provedor", uri)
    raise ValueError(f"Não achei o jwks_uri nos metadados de {base}. Defina MCP_OAUTH_JWKS_URL.")


class VerificadorJwt:
    """TokenVerifier do SDK: devolve None (401) para token inválido ou usuário fora da lista."""

    def __init__(self, config: OAuthConfig, chave_para=None) -> None:
        """Guarda a configuração; sem `chave_para`, as chaves vêm do JWKS do emissor."""
        self.config = config
        # chave_para(token) -> chave pública; nos testes, uma chave fixa.
        self._chave_para = chave_para

    def _resolver(self):
        if self._chave_para is None:
            url = self.config.jwks_url or descobrir_jwks(self.config.emissor)
            cliente = jwt.PyJWKClient(url, cache_keys=True, timeout=10)
            self._chave_para = lambda token: cliente.get_signing_key_from_jwt(token).key
        return self._chave_para

    def _verificar(self, token: str) -> AccessToken | None:
        try:
            chave = self._resolver()(token)
            dados = jwt.decode(
                token,
                chave,
                algorithms=ALGORITMOS,
                audience=self.config.audiencia,
                issuer=self.config.emissor,
                options={"require": ["exp", "sub", "iss", "aud"]},
            )
        except (jwt.PyJWTError, ValueError):
            return None
        sub = str(dados["sub"]).lower()
        # E-mail só identifica quando o provedor afirma que a caixa é da pessoa (OIDC email_verified).
        email = dados.get("email") if dados.get("email_verified") is True else None
        email = email.lower() if isinstance(email, str) else None
        # Entrada com "@" é e-mail: só vale pelo claim verificado, nunca por um `sub` com cara de e-mail.
        por_sub = "@" not in sub and sub in self.config.usuarios
        if not por_sub and email not in self.config.usuarios:
            return None
        escopos = dados.get("scope") or dados.get("scp") or []
        if isinstance(escopos, str):
            escopos = _lista(escopos)
        cliente = dados.get("azp") or dados.get("client_id") or ""
        return AccessToken(
            token=token,
            client_id=str(cliente),
            scopes=[s for s in escopos if isinstance(s, str)],
            expires_at=int(dados["exp"]),
            resource=self.config.recurso,
            subject=str(dados["sub"]),
        )

    async def verify_token(self, token: str) -> AccessToken | None:
        """Verifica o token de acesso; None vira 401."""
        # A busca da chave (rede) e a verificação são síncronas: fora do laço de eventos.
        return await anyio.to_thread.run_sync(self._verificar, token)


def parametros_servidor(config: OAuthConfig | None) -> dict[str, Any]:
    """Argumentos extras do MCPServer: auth (metadados RFC 9728 e 401 com resource_metadata) e verificador."""
    if config is None:
        return {}
    return {
        "auth": AuthSettings(
            issuer_url=config.emissor,
            resource_server_url=config.recurso,
            required_scopes=list(config.escopos) or None,
            # O aud já é conferido no JWT; o SDK confere de novo o resource devolvido pelo verificador.
            validate_token_resource=True,
        ),
        "token_verifier": VerificadorJwt(config),
    }
