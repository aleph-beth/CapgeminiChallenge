#!/usr/bin/env bash
# =============================================================================
# Entrypoint — Hermes Agent (Nous Research) + Hermes WebUI, backend OpenAI
#
# Argument optionnel : mode de lancement
#   (aucun) | webui   → dashboard web (:8787), lance l'agent in-process
#   gateway           → gateway messagerie (WhatsApp, etc.)
# =============================================================================
set -euo pipefail

MODE="${1:-webui}"

: "${HERMES_HOME:=/data}"
: "${HERMES_WEBUI_STATE_DIR:=$HERMES_HOME/webui}"
: "${HERMES_WEBUI_DEFAULT_WORKSPACE:=/workspace}"

mkdir -p "$HERMES_HOME" "$HERMES_WEBUI_STATE_DIR" "$HERMES_WEBUI_DEFAULT_WORKSPACE"

# ── Seed de la config au premier lancement ──────────────────────────────────
if [ ! -f "$HERMES_HOME/config.yaml" ]; then
  echo "[entrypoint] Config absente — copie du modèle OpenAI dans $HERMES_HOME/config.yaml"
  cp /opt/default-config.yaml "$HERMES_HOME/config.yaml"
else
  echo "[entrypoint] Config existante conservée : $HERMES_HOME/config.yaml"
fi

# ── Clés API ────────────────────────────────────────────────────────────────
# Le STT (Whisper) et le TTS OpenAI lisent VOICE_TOOLS_OPENAI_KEY en priorité,
# puis OPENAI_API_KEY. On mirroir la clé principale si besoin.
if [ -z "${VOICE_TOOLS_OPENAI_KEY:-}" ] && [ -n "${OPENAI_API_KEY:-}" ]; then
  export VOICE_TOOLS_OPENAI_KEY="$OPENAI_API_KEY"
fi

if [ -z "${OPENAI_API_KEY:-}" ]; then
  echo "[entrypoint] ATTENTION : OPENAI_API_KEY n'est pas défini — le chat, le STT et le TTS échoueront tant qu'il n'est pas fourni (voir .env)." >&2
fi

# Cache médias (WhatsApp) rangé dans le volume persistant.
export HERMES_IMAGE_CACHE_DIR="${HERMES_IMAGE_CACHE_DIR:-$HERMES_HOME/image_cache}"
export HERMES_DOCUMENT_CACHE_DIR="${HERMES_DOCUMENT_CACHE_DIR:-$HERMES_HOME/document_cache}"
export HERMES_AUDIO_CACHE_DIR="${HERMES_AUDIO_CACHE_DIR:-$HERMES_HOME/audio_cache}"

case "$MODE" in
  pair)
    # Appairage WhatsApp interactif (QR code). À lancer avec un TTY :
    #   docker compose run --rm -it hermes-gateway pair
    echo "[entrypoint] Appairage WhatsApp — scannez le QR code ci-dessous."
    cd /opt/hermes-agent
    exec hermes whatsapp
    ;;
  gateway)
    echo "[entrypoint] Démarrage du gateway messagerie Hermes (WhatsApp: ${WHATSAPP_ENABLED:-false})"
    cd /opt/hermes-agent
    exec hermes gateway
    ;;
  webui|*)
    echo "[entrypoint] Démarrage de Hermes WebUI sur ${HERMES_WEBUI_HOST:-0.0.0.0}:${HERMES_WEBUI_PORT:-8787}"
    cd /opt/hermes-webui
    exec python3 server.py
    ;;
esac
