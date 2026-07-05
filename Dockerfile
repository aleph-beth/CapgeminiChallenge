# =============================================================================
# Hermes (Nous Research) + Dashboard WebUI — image combinée, backend OpenAI
# =============================================================================
# Un seul conteneur : l'agent Hermes (NousResearch/hermes-agent) installé dans
# le même environnement Python que le dashboard (nesquena/hermes-webui), qui le
# lance in-process. Chat, Speech-to-Text (Whisper) et Text-to-Speech passent
# par l'API OpenAI → image CPU légère, sans dépendances ML lourdes.
#
# La même image sert aussi le gateway messagerie (WhatsApp via le pont Baileys) :
# voir le service "hermes-gateway" dans docker-compose.yml.
# =============================================================================

# ── Stage 1 : dépendances Node du pont WhatsApp (Baileys) ───────────────────
# La dépendance Baileys est épinglée sur un commit GitHub → npm a besoin de git,
# présent dans l'image node:20 complète (pas d'apt requis).
FROM node:20-bookworm AS bridge-builder
WORKDIR /bridge
COPY hermes-agent/scripts/whatsapp-bridge/package.json ./
RUN npm install --omit=dev --no-audit --no-fund

# ── Stage 2 : image finale ──────────────────────────────────────────────────
FROM python:3.12-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# NB : pas d'installation apt. L'image de base fournit déjà les certificats TLS
# et Python ; l'accès OpenAI (chat/STT/TTS) se fait en HTTPS via httpx/certifi.
# ffmpeg n'est pas requis : le STT OpenAI accepte l'audio du navigateur (webm)
# tel quel. (Le sandbox de build n'a de toute façon pas accès aux miroirs Debian.)
RUN pip install --upgrade pip setuptools wheel

# Runtime Node.js (uniquement le binaire) pour le pont WhatsApp Baileys.
COPY --from=node:20-bookworm-slim /usr/local/bin/node /usr/local/bin/node
RUN node --version

# ── 1) Agent Hermes (Nous Research) — dépendances "core" + aiohttp (WhatsApp) ─
# Pas d'extra [all] : on évite torch/faster-whisper/playwright. Le paquet
# "openai" (inclus dans les deps core) couvre le chat ET le STT Whisper.
# Install EDITABLE : indispensable pour que resolve_whatsapp_bridge_dir() trouve
# le pont sous /opt/hermes-agent/scripts/whatsapp-bridge (non embarqué au wheel).
# aiohttp est requis par l'adaptateur WhatsApp.
COPY hermes-agent /opt/hermes-agent
# node_modules du pont pré-installés (pas de npm/git/réseau au runtime).
COPY --from=bridge-builder /bridge/node_modules /opt/hermes-agent/scripts/whatsapp-bridge/node_modules
# Extra [mcp] : client MCP (streamable-HTTP/SSE) requis pour brancher des serveurs
# MCP externes (ex. le GraphRAG mcp-mdph). aiohttp : requis par l'adaptateur WhatsApp.
RUN pip install -e "/opt/hermes-agent[mcp]" && pip install aiohttp==3.14.1

# Stamp attendu par l'adaptateur WhatsApp : sha256(package.json)[:16] écrit dans
# node_modules/.hermes-pkg-hash. Sans lui, l'adaptateur croit les deps périmées
# et relance `npm install` au runtime (npm absent de l'image). Avec, il considère
# les deps fraîches et démarre le pont directement.
RUN python3 -c "import hashlib,pathlib; d=pathlib.Path('/opt/hermes-agent/scripts/whatsapp-bridge'); (d/'node_modules'/'.hermes-pkg-hash').write_text(hashlib.sha256((d/'package.json').read_bytes()).hexdigest()[:16])"

# ── 2) Dashboard WebUI + edge-tts (moteur TTS de secours) ───────────────────
COPY hermes-webui /opt/hermes-webui
RUN pip install -r /opt/hermes-webui/requirements.txt edge-tts

# ── Configuration runtime ───────────────────────────────────────────────────
# Le WebUI découvre l'agent via HERMES_WEBUI_AGENT_DIR et l'exécute avec le
# même interpréteur Python (les deux paquets sont installés au niveau système).
ENV HERMES_WEBUI_AGENT_DIR=/opt/hermes-agent \
    HERMES_WEBUI_PYTHON=/usr/local/bin/python3 \
    HERMES_HOME=/data \
    HERMES_WEBUI_STATE_DIR=/data/webui \
    HERMES_WEBUI_DEFAULT_WORKSPACE=/workspace \
    HERMES_WEBUI_HOST=0.0.0.0 \
    HERMES_WEBUI_PORT=8787

COPY config/config.yaml /opt/default-config.yaml
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh \
    && mkdir -p /data /workspace

EXPOSE 8787

ENTRYPOINT ["/entrypoint.sh"]
