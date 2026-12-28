"""
Modelos e inicialização do banco de dados SQLite (via aiosqlite).
"""
import aiosqlite
import json
from pathlib import Path

from database.paths import db_path

DB_PATH = db_path("orcamentos.db")


async def get_db():
    db = await aiosqlite.connect(DB_PATH)
    await db.execute("PRAGMA foreign_keys = ON;")
    return db


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS buscas (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                criado_em   TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
                tipo        TEXT    NOT NULL,          -- CATMAT | CATSER
                catcodigo   TEXT    NOT NULL,
                catdescricao TEXT   NOT NULL,
                cidade      TEXT    NOT NULL,
                estado      TEXT,
                raio_km     INTEGER NOT NULL,
                tipo_busca  TEXT    NOT NULL,          -- exata | similaridade
                total_empresas INTEGER DEFAULT 0,
                nome_busca  TEXT,
                owner_hash  TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS empresas_busca (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                busca_id    INTEGER NOT NULL REFERENCES buscas(id) ON DELETE CASCADE,
                place_id    TEXT,
                nome        TEXT    NOT NULL,
                endereco    TEXT,
                telefone    TEXT,
                whatsapp    TEXT,
                email       TEXT,
                site        TEXT,
                latitude    REAL,
                longitude   REAL,
                relevancia  INTEGER DEFAULT 0,
                dados_extra TEXT    -- JSON com dados adicionais
            );

            CREATE TABLE IF NOT EXISTS cache_places (
                cache_key   TEXT PRIMARY KEY,
                dados       TEXT NOT NULL,
                criado_em   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                expira_em   TEXT NOT NULL
            );
        """)
        # Bancos já existentes antes da introdução do dono da busca.
        cursor = await db.execute("PRAGMA table_info(buscas)")
        colunas = {row[1] for row in await cursor.fetchall()}
        if "owner_hash" not in colunas:
            await db.execute("ALTER TABLE buscas ADD COLUMN owner_hash TEXT NOT NULL DEFAULT ''")
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_buscas_owner_hash ON buscas(owner_hash)"
        )
        await db.commit()
