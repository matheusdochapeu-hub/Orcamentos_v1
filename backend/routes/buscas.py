"""
Rotas para salvar, listar e excluir buscas no SQLite.
"""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Optional
import hashlib
import hmac
import json
import os
import aiosqlite
from database.models import DB_PATH

router = APIRouter(prefix="/api/buscas", tags=["Buscas Salvas"])


def _hash_owner(token: str) -> str:
    """O token do cliente nunca é gravado; guardamos só o hash."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _admin_ok(x_admin_token: str) -> bool:
    esperado = os.getenv("ADMIN_TOKEN", "")
    fornecido = (x_admin_token or "").strip()
    return bool(esperado and fornecido and hmac.compare_digest(fornecido, esperado))


def _client_token(x_client_token: str) -> str:
    token = (x_client_token or "").strip()
    if len(token) < 16:
        raise HTTPException(
            status_code=401,
            detail="Identificação do cliente ausente ou inválida.",
        )
    return token


class SalvarBuscaRequest(BaseModel):
    nome_busca: Optional[str] = Field(default=None, max_length=200)
    tipo: str = Field(max_length=16)               # CATMAT | CATSER
    catcodigo: str = Field(max_length=64)
    catdescricao: str = Field(max_length=2000)
    cidade: str = Field(max_length=200)
    estado: Optional[str] = Field(default="", max_length=8)
    raio_km: int = Field(ge=0, le=5000)
    tipo_busca: str = Field(max_length=32)
    empresas: list[dict] = Field(default_factory=list, max_length=2000)    # lista completa de empresas


@router.post("/salvar")
async def salvar_busca(
    req: SalvarBuscaRequest,
    x_client_token: str = Header(default="", alias="X-Client-Token"),
):
    """Salva uma busca completa no banco de dados, vinculada ao cliente."""
    owner_hash = _hash_owner(_client_token(x_client_token))
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        cursor = await db.execute(
            """INSERT INTO buscas
               (nome_busca, tipo, catcodigo, catdescricao, cidade, estado, raio_km, tipo_busca, total_empresas, owner_hash)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                req.nome_busca or f"{req.catdescricao[:40]} — {req.cidade}",
                req.tipo,
                req.catcodigo,
                req.catdescricao,
                req.cidade,
                req.estado or "",
                req.raio_km,
                req.tipo_busca,
                len(req.empresas),
                owner_hash,
            ),
        )
        busca_id = cursor.lastrowid

        # Salva empresas
        for emp in req.empresas:
            await db.execute(
                """INSERT INTO empresas_busca
                   (busca_id, place_id, nome, endereco, telefone, whatsapp, email, site, latitude, longitude, relevancia, dados_extra)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    busca_id,
                    emp.get("place_id", ""),
                    emp.get("nome", ""),
                    emp.get("endereco", ""),
                    emp.get("telefone", ""),
                    emp.get("whatsapp", ""),
                    emp.get("email", ""),
                    emp.get("site", ""),
                    emp.get("lat"),
                    emp.get("lng"),
                    emp.get("relevancia", 0),
                    json.dumps({
                        "avaliacao": emp.get("avaliacao_google"),
                        "tipos": emp.get("tipos", []),
                        "descricao": emp.get("descricao", ""),
                    }, ensure_ascii=False),
                ),
            )

        await db.commit()

    return {"id": busca_id, "mensagem": "Busca salva com sucesso"}


@router.get("/listar")
async def listar_buscas(
    x_client_token: str = Header(default="", alias="X-Client-Token"),
    x_admin_token: str = Header(default="", alias="X-Admin-Token"),
):
    """Lista as buscas salvas do cliente; admin pode ver todas."""
    admin = _admin_ok(x_admin_token)
    if admin:
        sql = (
            "SELECT id, nome_busca, tipo, catdescricao, cidade, raio_km, "
            "total_empresas, criado_em FROM buscas ORDER BY criado_em DESC"
        )
        params = ()
    else:
        owner_hash = _hash_owner(_client_token(x_client_token))
        sql = (
            "SELECT id, nome_busca, tipo, catdescricao, cidade, raio_km, "
            "total_empresas, criado_em FROM buscas WHERE owner_hash = ? "
            "ORDER BY criado_em DESC"
        )
        params = (owner_hash,)

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(sql, params)
        rows = await cursor.fetchall()

    return {"buscas": [dict(r) for r in rows]}


@router.get("/{busca_id}")
async def obter_busca(
    busca_id: int,
    x_client_token: str = Header(default="", alias="X-Client-Token"),
    x_admin_token: str = Header(default="", alias="X-Admin-Token"),
):
    """Retorna uma busca completa com todas as empresas, se for do cliente."""
    admin = _admin_ok(x_admin_token)
    owner_hash = "" if admin else _hash_owner(_client_token(x_client_token))

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        cursor = await db.execute("SELECT * FROM buscas WHERE id = ?", (busca_id,))
        busca = await cursor.fetchone()
        if not busca or (not admin and busca["owner_hash"] != owner_hash):
            raise HTTPException(404, "Busca não encontrada")

        cursor2 = await db.execute(
            "SELECT * FROM empresas_busca WHERE busca_id = ? ORDER BY relevancia DESC",
            (busca_id,),
        )
        empresas = await cursor2.fetchall()

    busca_dict = dict(busca)
    busca_dict.pop("owner_hash", None)
    return {
        "busca": busca_dict,
        "empresas": [dict(e) for e in empresas],
    }


@router.delete("/{busca_id}")
async def excluir_busca(
    busca_id: int,
    x_client_token: str = Header(default="", alias="X-Client-Token"),
    x_admin_token: str = Header(default="", alias="X-Admin-Token"),
):
    """Exclui uma busca e todas as empresas associadas, se for do cliente."""
    admin = _admin_ok(x_admin_token)
    owner_hash = "" if admin else _hash_owner(_client_token(x_client_token))

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        if admin:
            cursor = await db.execute(
                "SELECT id FROM buscas WHERE id = ?", (busca_id,)
            )
        else:
            cursor = await db.execute(
                "SELECT id FROM buscas WHERE id = ? AND owner_hash = ?",
                (busca_id, owner_hash),
            )
        if not await cursor.fetchone():
            raise HTTPException(404, "Busca não encontrada")
        await db.execute("DELETE FROM buscas WHERE id = ?", (busca_id,))
        await db.commit()
    return {"mensagem": "Busca excluída com sucesso"}
