#!/usr/bin/env python3
"""
Serveur MCP « mdph » — expose la base GraphRAG LightRAG (portail Mon Parcours Handicap)
à Hermes sous forme d'un outil interrogeable.

Transport : streamable-HTTP sur :8000, endpoint /mcp.
Enregistrement côté Hermes :  hermes mcp add mdph --url http://mcp-mdph:8000/mcp
"""
from __future__ import annotations

import os
import re

import httpx
from mcp.server.fastmcp import FastMCP

LIGHTRAG_URL = os.getenv("LIGHTRAG_URL", "http://lightrag:9621").rstrip("/")
LIGHTRAG_API_KEY = os.getenv("LIGHTRAG_API_KEY", "").strip()
DEFAULT_MODE = os.getenv("RAG_MODE", "hybrid")

mcp = FastMCP("mdph", host="0.0.0.0", port=int(os.getenv("MCP_PORT", "8000")))


def _headers() -> dict:
    return {"X-API-Key": LIGHTRAG_API_KEY} if LIGHTRAG_API_KEY else {}


async def _query(question: str, mode: str, only_context: bool = False) -> dict:
    payload = {"query": question, "mode": mode, "only_need_context": only_context}
    async with httpx.AsyncClient(timeout=180.0) as client:
        r = await client.post(f"{LIGHTRAG_URL}/query", json=payload, headers=_headers())
        r.raise_for_status()
        return r.json()


@mcp.tool()
async def rechercher_handicap(question: str, mode: str = DEFAULT_MODE) -> str:
    """Recherche une réponse fondée dans la documentation OFFICIELLE française du handicap
    (portail Mon Parcours Handicap : droits, aides — AAH, PCH, RQTH, AEEH —, démarches MDPH,
    scolarité, emploi, vie quotidienne).

    À utiliser dès qu'une question porte sur les droits, aides ou démarches liés au handicap,
    afin de répondre à partir des sources officielles plutôt que de mémoire.

    Args:
        question: La question de l'utilisateur, en français.
        mode: Stratégie de recherche LightRAG — "hybrid" (défaut), "local", "global" ou "mix".

    Returns:
        La réponse synthétisée à partir des documents officiels, suivie des URLs sources.
    """
    data = await _query(question, mode)
    answer = data.get("response") or data.get("answer") or ""
    if not answer:
        answer = "Aucune information trouvée dans la base documentaire."

    # Récupère le contexte pour extraire les URLs sources (frontmatter source_url).
    sources: list[str] = []
    try:
        ctx = await _query(question, mode, only_context=True)
        ctx_text = ctx.get("response") or str(ctx)
        sources = sorted(set(re.findall(r"source_url:\s*(\S+)", ctx_text)))
    except Exception:  # noqa: BLE001
        pass

    if sources:
        answer += "\n\nSources :\n" + "\n".join(f"- {u}" for u in sources[:8])
    answer += "\n\n(Information à titre indicatif — ne remplace pas un conseil juridique ou médical.)"
    return answer


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
