# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
import os
import sqlite3
import sys
import time
from pathlib import Path

import pytest

MCP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MCP_DIR))

SCHEMA = """
CREATE TABLE chats (jid TEXT PRIMARY KEY, name TEXT, last_message INTEGER);
CREATE TABLE messages (id TEXT NOT NULL, chat_jid TEXT NOT NULL, sender TEXT, from_me INTEGER NOT NULL,
  timestamp INTEGER NOT NULL, kind TEXT NOT NULL, text TEXT, PRIMARY KEY (chat_jid, id));
"""


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    db = tmp_path_factory.mktemp("wa") / "messages.db"
    agora = int(time.time())
    with sqlite3.connect(db) as conn:
        conn.executescript(SCHEMA)
        conn.execute("INSERT INTO chats VALUES (?, ?, ?)", ("5511900000001@s.whatsapp.net", "Inquilino Teste", agora))
        conn.execute(
            "INSERT INTO chats VALUES (?, ?, ?)", ("5511900000002@s.whatsapp.net", "Proprietária Teste", agora - 10)
        )
        # Conta antiga, sem o nono dígito, e um fixo.
        conn.execute("INSERT INTO chats VALUES (?, ?, ?)", ("552190000003@s.whatsapp.net", "Fiador Antigo", agora - 20))
        conn.execute(
            "INSERT INTO chats VALUES (?, ?, ?)", ("551130000004@s.whatsapp.net", "Escritório Fixo", agora - 30)
        )
        conn.execute("INSERT INTO chats VALUES (?, ?, ?)", ("120363000000000000@g.us", "Grupo Condomínio", agora - 40))
        msgs = [
            (
                "m1",
                "5511900000001@s.whatsapp.net",
                "Inquilino Teste",
                0,
                agora - 3600,
                "texto",
                "Bom dia, o reajuste do aluguel já saiu?",
            ),
            (
                "m2",
                "5511900000001@s.whatsapp.net",
                "Eu",
                1,
                agora - 3500,
                "texto",
                "Meu CPF é 529.982.247-25 e o telefone 11900000001",
            ),
            (
                "m3",
                "5511900000002@s.whatsapp.net",
                "Proprietária Teste",
                0,
                agora - 100,
                "texto",
                "CNPJ 11444777000161, conta para repasse",
            ),
            ("m4", "5511900000002@s.whatsapp.net", "Proprietária Teste", 0, agora - 50, "imagem", None),
            (
                "m5",
                "552190000003@s.whatsapp.net",
                "Fiador Antigo",
                0,
                agora - 20,
                "texto",
                "Sou fiador, CPF 52998224725",
            ),
            # Áudios: um com duração (ponte nova, arquivo baixado) e um antigo, sem arquivo.
            ("AUDIO1", "5511900000001@s.whatsapp.net", "Eu", 1, agora - 3400, "áudio", "1:42"),
            (
                "AUDIO2",
                "5511900000001@s.whatsapp.net",
                "Eu",
                1,
                agora - 3300,
                "áudio",
                "[mensagem de voz, não transcrita]",
            ),
            # Áudio longo já transcrito pela ponte (-transcricao).
            ("AUDIO3", "552190000003@s.whatsapp.net", "Fiador Antigo", 0, agora - 30, "áudio", "12:05"),
            # Grupo: ler_conversa lê pelo nome do grupo, com o autor de cada mensagem.
            (
                "G1",
                "120363000000000000@g.us",
                "Síndico Teste",
                0,
                agora - 7200,
                "texto",
                "Reunião de condomínio quinta",
            ),
        ]
        conn.executemany("INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?)", msgs)
        conn.execute(
            "CREATE TABLE transcricoes (chat_jid TEXT NOT NULL, id TEXT NOT NULL, texto TEXT NOT NULL, PRIMARY KEY (chat_jid, id))"
        )
        conn.execute(
            "INSERT INTO transcricoes VALUES (?, ?, ?)",
            ("552190000003@s.whatsapp.net", "AUDIO3", "Sobre a vistoria do apartamento, meu CPF é 529.982.247-25"),
        )
    (db.parent / "midias").mkdir()
    audios = db.parent / "audios"
    audios.mkdir()
    (audios / "AUDIO1.ogg").write_bytes(b"OggS-audio-de-teste")
    os.environ.update(
        WA_DB=str(db),
        WA_MCP_TOKEN="t" * 40,
        WA_CONTA="teste",
        WA_EU="Eu",
        WA_MIDIAS=str(db.parent / "midias"),
        WA_TRANSCRICAO_URL="http://127.0.0.1:9/v1/audio/transcriptions",  # trocado nos testes por um servidor falso
    )
    import server as srv

    return srv
