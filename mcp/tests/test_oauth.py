# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""OAuth 2.1 do MCP remoto: configuração, verificação do JWT e o 401/metadados no HTTP."""

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from oauth import OAuthConfig, VerificadorJwt, carregar_oauth, descobrir_jwks, parametros_servidor
from starlette.testclient import TestClient

URL = "https://mcp.exemplo.com.br/whatsapp/mcp"
EMISSOR = "https://login.exemplo.com.br/"
CHAVE = ec.generate_private_key(ec.SECP256R1())
CFG = OAuthConfig(recurso=URL, emissor=EMISSOR, audiencia=URL, usuarios=("dono@exemplo.com.br",))


def token(chave=CHAVE, alg="ES256", **claims):
    dados = {
        "sub": "auth0|123",
        "email": "dono@exemplo.com.br",
        "email_verified": True,
        "iss": EMISSOR,
        "aud": URL,
        "exp": int(time.time()) + 300,
        "scope": "mcp",
        "azp": "claude",
    }
    dados.update(claims)
    dados = {k: v for k, v in dados.items() if v is not None}
    return jwt.encode(dados, chave, algorithm=alg)


def verificador(cfg=CFG):
    return VerificadorJwt(cfg, chave_para=lambda _t: CHAVE.public_key())


def test_configuracao():
    assert carregar_oauth({}) is None
    with pytest.raises(ValueError, match="MCP_URL_PUBLICA"):
        carregar_oauth({"MCP_OAUTH_EMISSOR": EMISSOR})
    with pytest.raises(ValueError, match="MCP_OAUTH_USUARIOS"):
        carregar_oauth({"MCP_OAUTH_EMISSOR": EMISSOR, "MCP_URL_PUBLICA": URL})
    with pytest.raises(ValueError, match="HTTPS"):
        carregar_oauth({"MCP_OAUTH_EMISSOR": "http://login", "MCP_URL_PUBLICA": URL, "MCP_OAUTH_USUARIOS": "a"})
    cfg = carregar_oauth(
        {
            "MCP_OAUTH_EMISSOR": EMISSOR,
            "MCP_URL_PUBLICA": URL,
            "MCP_OAUTH_USUARIOS": "Dono@Exemplo.com.br, auth0|9",
            "MCP_OAUTH_ESCOPOS": "mcp",
        }
    )
    assert cfg.usuarios == ("dono@exemplo.com.br", "auth0|9")
    assert cfg.audiencia == URL and cfg.escopos == ("mcp",) and cfg.host == "mcp.exemplo.com.br"


def test_descobre_jwks_no_emissor():
    pedidos = []

    def get_json(url):
        pedidos.append(url)
        if url.endswith("openid-configuration"):
            raise OSError("404")
        return {"jwks_uri": "https://login.exemplo.com.br/jwks"}

    assert descobrir_jwks(EMISSOR, get_json) == "https://login.exemplo.com.br/jwks"
    assert pedidos[-1] == "https://login.exemplo.com.br/.well-known/oauth-authorization-server"
    with pytest.raises(ValueError, match="MCP_OAUTH_JWKS_URL"):
        descobrir_jwks(EMISSOR, lambda _u: {})


@pytest.mark.anyio
async def test_token_valido():
    acesso = await verificador().verify_token(token())
    assert acesso.subject == "auth0|123" and acesso.client_id == "claude"
    assert acesso.scopes == ["mcp"] and acesso.resource == URL


@pytest.mark.anyio
@pytest.mark.parametrize(
    "ruim",
    [
        {"aud": "https://outro.exemplo.com.br/mcp"},
        {"iss": "https://falso.exemplo.com.br/"},
        {"exp": int(time.time()) - 60},
        {"sub": None},
        {"email": "outro@exemplo.com.br"},
        {"email_verified": None},
        {"email_verified": False},
        {"email_verified": "true"},
        {"sub": "dono@exemplo.com.br", "email": None, "email_verified": None},
    ],
)
async def test_token_recusado(ruim):
    assert await verificador().verify_token(token(**ruim)) is None


@pytest.mark.anyio
async def test_sub_na_lista_nao_depende_do_email():
    cfg = OAuthConfig(recurso=URL, emissor=EMISSOR, audiencia=URL, usuarios=("auth0|123",))
    assert await verificador(cfg).verify_token(token(email_verified=None)) is not None


@pytest.mark.anyio
async def test_assinatura_e_algoritmo():
    outra = ec.generate_private_key(ec.SECP256R1())
    assert await verificador().verify_token(token(chave=outra)) is None
    hs = jwt.encode({"sub": "x", "iss": EMISSOR, "aud": URL, "exp": int(time.time()) + 60}, "s" * 32, algorithm="HS256")
    assert await verificador().verify_token(hs) is None


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_http_exige_token_e_publica_metadados():
    params = parametros_servidor(CFG)
    params["token_verifier"] = verificador()
    app = MCPServer("teste", **params).streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(allowed_hosts=["localhost", "localhost:*"]),
    )
    corpo = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}},
    }
    cab = {"accept": "application/json, text/event-stream", "content-type": "application/json"}
    with TestClient(app, base_url="http://localhost") as c:
        r = c.post("/mcp", json=corpo, headers=cab)
        assert r.status_code == 401
        assert "resource_metadata=" in r.headers["www-authenticate"]
        assert "/.well-known/oauth-protected-resource/whatsapp/mcp" in r.headers["www-authenticate"]
        meta = c.get("/.well-known/oauth-protected-resource/whatsapp/mcp").json()
        assert meta["resource"] == URL and meta["authorization_servers"] == [EMISSOR]
        r = c.post(
            "/mcp", json=corpo, headers={**cab, "authorization": f"Bearer {token(email='outro@exemplo.com.br')}"}
        )
        assert r.status_code == 401
        r = c.post("/mcp", json=corpo, headers={**cab, "authorization": f"Bearer {token()}"})
        assert r.status_code == 200, r.text
