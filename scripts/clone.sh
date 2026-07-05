#!/usr/bin/env bash
# Récupère (ou met à jour) les sources vendored nécessaires au build Docker.
set -euo pipefail
cd "$(dirname "$0")/.."

clone_or_pull () {
  local url="$1" dir="$2"
  if [ -d "$dir/.git" ]; then
    echo "== Mise à jour $dir"
    git -C "$dir" pull --ff-only
  else
    echo "== Clonage $url -> $dir"
    git clone --depth 1 "$url" "$dir"
  fi
}

clone_or_pull https://github.com/NousResearch/hermes-agent.git hermes-agent
clone_or_pull https://github.com/nesquena/hermes-webui.git    hermes-webui
echo "OK — sources prêtes pour 'docker compose up -d --build'."
