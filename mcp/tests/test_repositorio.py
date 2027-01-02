# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""
Regras do repositório: imagens endurecidas, SLSA Build Level 3, VEX, anti-vazamento e links.

Trazidas do `arquitetura.test.ts` do monorepo na cisão (ADR 0006).
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

RAIZ = Path(__file__).resolve().parents[2]
DOCKERFILES = ["docker/whisper.Dockerfile", "bridge/Dockerfile", "mcp/Dockerfile"]


def ler(arquivo: str) -> str:
    return (RAIZ / arquivo).read_text(encoding="utf-8")


def instrucoes(arquivo: str) -> list[str]:
    texto = ler(arquivo).replace("\\\n", " ")
    return [linha.strip() for linha in texto.split("\n") if linha.strip() and not linha.strip().startswith("#")]


def arquivos_versionados() -> list[str]:
    try:
        saida = subprocess.run(
            ["git", "ls-files"], cwd=RAIZ, check=True, capture_output=True, text=True, encoding="utf-8"
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("fora de um clone git")
    return [f for f in saida.splitlines() if (RAIZ / f).is_file()]


def job(workflow: str, nome: str) -> str:
    """Trecho de um job (de '  nome:' até o próximo job) num workflow do GitHub Actions."""
    inicio = workflow.find(f"\n  {nome}:\n")
    assert inicio > -1, f"job {nome}"
    resto = workflow[inicio + 1 :]
    fim = re.search(r"\n {2}[a-z][\w-]*:\n", resto[1:])
    return resto if fim is None else resto[: fim.start() + 2]


# --- Imagens ---


@pytest.mark.parametrize("arquivo", DOCKERFILES)
def test_from_fixado_por_digest(arquivo):
    estagios: set[str] = set()
    for linha in instrucoes(arquivo):
        m = re.match(r"^FROM\s+(?:--\S+\s+)*(\S+)(?:\s+AS\s+(\S+))?", linha, re.I)
        if not m:
            continue
        if m.group(1) not in estagios:
            assert re.search(r"@sha256:[0-9a-f]{64}$", m.group(1)), f"{arquivo}: {linha}"
        if m.group(2):
            estagios.add(m.group(2))


@pytest.mark.parametrize("arquivo", DOCKERFILES)
def test_roda_sem_root(arquivo):
    linhas = instrucoes(arquivo)
    usuarios = [linha.split()[1] for linha in linhas if re.match(r"^USER\s", linha, re.I)]
    ultimo_from = next((linha for linha in reversed(linhas) if re.match(r"^FROM\s", linha, re.I)), "")
    if usuarios:
        assert not re.match(r"^(root|0)(:|$)", usuarios[-1]), arquivo
    else:
        assert re.search(r":nonroot(@|\s|$)", ultimo_from), f"{arquivo}: sem USER e a imagem final não é :nonroot"


@pytest.mark.parametrize("arquivo", DOCKERFILES)
def test_tag_estavel(arquivo):
    for linha in (x for x in instrucoes(arquivo) if re.match(r"^FROM\s", x, re.I)):
        tag = (re.search(r":([^@\s]+)@", linha) or [None, ""])[1]
        assert not re.search(r"(alpha|beta|rc|\d(a|b)\d)", tag, re.I), f"{arquivo}: {linha}"


@pytest.mark.parametrize("arquivo", DOCKERFILES)
def test_healthcheck(arquivo):
    checks = [linha for linha in instrucoes(arquivo) if re.match(r"^HEALTHCHECK\s", linha, re.I)]
    assert len(checks) == 1, f"{arquivo}: sem HEALTHCHECK"
    assert re.search(r"--interval=\S+", checks[0])
    assert re.search(r"--timeout=\S+", checks[0])
    assert not re.search(r"\bcurl\b", checks[0])


@pytest.mark.parametrize("arquivo", DOCKERFILES)
def test_sem_credenciais_em_env_ou_arg(arquivo):
    ruins = [
        linha
        for linha in instrucoes(arquivo)
        if re.match(r"^(ENV|ARG)\s", linha, re.I)
        and re.search(r"(TOKEN|SECRET|PASSWORD|PASSWD|SENHA|API_?KEY|PRIVATE_?KEY|CREDENTIAL)", linha, re.I)
    ]
    assert ruins == []


def test_imagem_python_aplica_correcoes_do_debian():
    run = "\n".join(instrucoes("mcp/Dockerfile"))
    assert "apt-get upgrade -y --no-install-recommends" in run
    assert "rm -rf /var/lib/apt/lists/*" in run


def test_imagem_python_sem_pip_setuptools_wheel_ensurepip():
    run = "\n".join(instrucoes("mcp/Dockerfile"))
    assert "pip uninstall -y pip setuptools wheel" in run
    assert re.search(r"rm -rf [^\n]*ensurepip", run)
    assert re.search(r"'pip', 'setuptools'[^\n]*find_spec[^\n]*assert not", run)
    assert not re.search(r"^setuptools==", ler("mcp/requirements.txt"), re.M)


def test_minimos_da_varredura_no_lockfile():
    lock = json.loads(ler("package-lock.json"))
    minimos = {"tar": (8, 0, 2), "glob": (14, 0, 6), "minimatch": (11, 0, 8)}
    for caminho, info in lock.get("packages", {}).items():
        nome = caminho.split("node_modules/")[-1]
        versao = info.get("version")
        if versao and nome in minimos:
            atual = tuple(int(p) for p in re.findall(r"\d+", versao)[:3])
            assert atual >= minimos[nome], f"{caminho}@{versao}"


def test_whisper_runtime_distroless():
    ultimo = [linha for linha in instrucoes("docker/whisper.Dockerfile") if linha.startswith("FROM ")][-1]
    assert ultimo.startswith("FROM gcr.io/distroless/cc-debian13:nonroot@sha256:")


# --- GitHub Actions e SLSA Build Level 3 ---


def test_actions_fixadas_por_sha():
    ruins = []
    for wf in sorted((RAIZ / ".github/workflows").glob("*.yml")):
        for linha in wf.read_text(encoding="utf-8").splitlines():
            m = re.search(r"uses:\s*([^\s#]+)", linha)
            if not m or m.group(1).startswith("./"):
                continue
            alvo = m.group(1)
            if not re.search(r"@[0-9a-f]{40}$", alvo):
                ruins.append(f"{wf.name}: {alvo}")
    assert ruins == []


def test_release_build_so_le_e_atestado_separado():
    release = ler(".github/workflows/release.yml")
    assert "uses: ./.github/workflows/release-mcpb.yml" in job(release, "mcpb-whatsapp")
    wf = ler(".github/workflows/release-mcpb.yml")
    build = job(wf, "build")
    assert re.search(r"permissions:\n {6}contents: read\n {4}steps:", build)
    assert not re.search(r"id-token|attestations|attest-build-provenance", build)
    assert "actions/attest-build-provenance@" in job(wf, "atestado")
    assert not re.search(r"actions/checkout|npm ", job(wf, "atestado"))
    anexar = job(release, "anexar-whatsapp")
    assert '--signer-workflow "$GITHUB_REPOSITORY/.github/workflows/release-mcpb.yml"' in anexar
    assert not re.search(r"id-token|attestations", anexar)


def test_release_compila_a_ponte_de_forma_reproduzivel():
    build = job(ler(".github/workflows/release-mcpb.yml"), "build")
    assert 'CGO_ENABLED=0 GOOS=$os GOARCH=$arch go build -trimpath -ldflags="-s -w"' in build
    alvos = re.search(r"for alvo in ([^;]+);", build).group(1).split()
    assert alvos == ["darwin/arm64", "darwin/amd64", "windows/amd64", "linux/amd64", "linux/arm64"]
    assert re.search(
        r"actions/setup-go@[0-9a-f]{40} # v[\d.]+\n {8}with:\n {10}go-version-file: [^\n]+\n {10}cache: false\n", build
    )
    assert "sha256sum *.mcpb wa-bridge-*" in build


def test_release_publica_vex_e_proveniencia_e_so_publica_no_fim():
    release = ler(".github/workflows/release.yml")
    assert "dist-mcpb/openvex.json" in release
    assert 'cp "$PACOTE" "$TAG.intoto.jsonl"' in ler(".github/workflows/release-mcpb.yml")
    assert "dist-mcpb/*.intoto.jsonl" in release
    assert re.search(
        r"publicar-whatsapp:\n(?:.*\n)*?    needs: \[release-please, imagens-whatsapp, anexar-whatsapp\]", release
    )
    assert "gh release create" not in release
    cfg = json.loads(ler("release-please-config.json"))
    assert cfg["draft"] is True
    assert cfg["force-tag-creation"] is True


def test_release_concede_ao_docker_yml_as_permissoes_dos_jobs_dele():
    chamador = job(ler(".github/workflows/release.yml"), "imagens-whatsapp")
    for permissao in (
        "packages: write",
        "id-token: write",
        "attestations: write",
        "security-events: write",
    ):
        assert permissao in chamador


def test_docker_image_nao_assina():
    docker = ler(".github/workflows/docker.yml")
    assert not re.search(r"id-token|attestations|attest-build-provenance", job(docker, "image"))
    assert not re.search(r"\n {2}push:\n", docker)
    assert "uses: ./.github/workflows/docker.yml" in ler(".github/workflows/docker-main.yml")
    assert "actions/attest-build-provenance@" in job(docker, "atestado")


# --- VEX ---

JUSTIFICATIVAS = {
    "component_not_present",
    "vulnerable_code_not_present",
    "vulnerable_code_not_in_execute_path",
    "vulnerable_code_cannot_be_controlled_by_adversary",
    "inline_mitigations_already_exist",
}


def test_openvex_valido():
    vex = json.loads(ler(".openvex.json"))
    assert re.match(r"^https://openvex\.dev/ns/v0\.", vex["@context"])
    assert vex["author"]
    assert vex["version"] >= 1
    assert isinstance(vex["statements"], list)
    for d in vex["statements"]:
        assert d["vulnerability"]["name"]
        assert d["products"]
        assert d["status"] in {"not_affected", "affected", "fixed", "under_investigation"}
        if d["status"] == "not_affected":
            assert d.get("justification") in JUSTIFICATIVAS
            assert len(d.get("impact_statement") or "") > 20


# --- Anti-vazamento e documentação ---

BINARIOS = re.compile(r"\.(png|jpe?g|gif|ico|pdf|woff2?|zip|gz)$", re.I)
GERADOS = re.compile(r"(^|/)(package-lock\.json|go\.sum|requirements[^/]*\.txt)$")
PADROES = [
    ("chave privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY")),
    ("chave do Google", re.compile(r"AIza[0-9A-Za-z_-]{20,}")),
    ("token OAuth do Google", re.compile(r"ya29\.[0-9A-Za-z_-]{20,}")),
    ("token do GitHub", re.compile(r"gh[pousr]_[0-9A-Za-z]{20,}")),
]


def analisaveis() -> list[str]:
    return [
        f
        for f in arquivos_versionados()
        if "/tests/" not in f
        and not f.endswith("_test.go")
        and f != "test-utils/fixtures-seguranca.json"
        and not BINARIOS.search(f)
        and not GERADOS.search(f)
    ]


def test_nao_versiona_env_nem_bancos():
    arquivos = arquivos_versionados()
    ruins = [f for f in arquivos if re.search(r"(^|/)\.env(\..+)?$", f) and not f.endswith(".env.example")]
    bancos = [f for f in arquivos if re.search(r"\.(db|sqlite3?)(-wal|-shm)?$", f, re.I)]
    assert ruins + bancos == []


@pytest.mark.parametrize(("nome", "padrao"), PADROES, ids=[p[0] for p in PADROES])
def test_sem_segredos(nome, padrao):
    assert [f for f in analisaveis() if padrao.search(ler(f))] == [], nome


def test_sem_ips_reais():
    permitido = re.compile(r"^(127\.0\.0\.1|0\.0\.0\.0|192\.0\.2\.\d+|198\.51\.100\.\d+|203\.0\.113\.\d+)$")
    achados = []
    for f in analisaveis():
        for m in re.finditer(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.]|\.\d)", ler(f)):
            if any(int(p) > 255 for p in m.group(1).split(".")):
                continue
            if not permitido.match(m.group(1)):
                achados.append(f"{f}: {m.group(1)}")
    assert achados == []


def test_links_relativos_dos_md_existem():
    quebrados = []
    # O CHANGELOG é gerado pelo release-please e guarda links da época do monorepo.
    for f in (x for x in arquivos_versionados() if x.endswith(".md") and x != "CHANGELOG.md"):
        texto = re.sub(r"`[^`\n]*`", "", re.sub(r"```[\s\S]*?```", "", ler(f)))
        for m in re.finditer(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)", texto):
            alvo = m.group(1)
            if re.match(r"^([a-z][a-z0-9+.-]*:|#|//)", alvo, re.I):
                continue
            caminho = unquote(alvo.split("#")[0].split("?")[0])
            if not caminho or caminho.startswith("/"):
                continue
            if not (RAIZ / Path(f).parent / caminho).exists():
                quebrados.append(f"{f} -> {alvo}")
    assert quebrados == []
