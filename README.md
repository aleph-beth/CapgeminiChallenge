# Capgemini Hermes — Assistant IA vocal & documentaire au service de l'autonomie

Déploiement **Docker** self-hosted d'un assistant IA complet, bâti sur le **Hermes Agent de
[Nous Research](https://github.com/NousResearch/hermes-agent)** et son **dashboard web**
([hermes-webui](https://github.com/nesquena/hermes-webui)), propulsé par **OpenAI** :

- 🧠 **Chat** — l'agent Hermes, piloté par **OpenAI** (`gpt-5.4-mini`, modèle de raisonnement).
- 🎤 **Speech-to-Text** — transcription **OpenAI Whisper** (`gpt-4o-transcribe`).
- 🔊 **Text-to-Speech** — synthèse vocale **OpenAI** (`gpt-4o-mini-tts`).
- 💬 **WhatsApp** — dialoguez avec Hermes depuis votre téléphone (pont Baileys).
- 📚 **GraphRAG** — base documentaire officielle du handicap
  ([monparcourshandicap.gouv.fr](https://www.monparcourshandicap.gouv.fr/)) branchée via MCP :
  réponses **fondées et sourcées** sur les droits, aides et démarches.

Le tout **sans GPU** : toute l'inférence passe par l'API OpenAI, avec **une seule clé**.

> 📖 **Installation pas-à-pas : voir [`INSTALL.md`](INSTALL.md).**

---

## Architecture

```
                    ┌──────────────── réseau Docker Compose ────────────────┐
   navigateur ─────▶│  hermes (dashboard :8787)   ── chat/STT/TTS ─▶ OpenAI │
   téléphone ──────▶│  hermes-gateway (WhatsApp)   ── chat ─────────▶ OpenAI │
                    │        │                                               │
                    │        └── outil MCP « rechercher_handicap » ──▶       │
                    │  mcp-mdph (:8000) ──▶ lightrag (:9621) ──▶ OpenAI       │
                    │                          ▲  index graphe+vecteurs       │
                    │  mdph-scraper ──▶ (rag-inputs) ─┘  (monparcourshandicap) │
                    └────────────────────────────────────────────────────────┘
   État persistant : volumes  hermes-data (/data), rag-storage, rag-inputs
```

| Service | Rôle | Profil |
|---|---|---|
| `hermes` | Dashboard web + agent in-process (chat, voix) | *(défaut)* |
| `hermes-gateway` | Passerelle WhatsApp (pont Baileys) | `whatsapp` |
| `lightrag` | Moteur GraphRAG (image officielle HKUDS) | `rag` |
| `mcp-mdph` | Proxy MCP exposant l'outil `rechercher_handicap` | `rag` |
| `mdph-scraper` | Collecte du portail Mon Parcours Handicap | `rag-scrape` |

L'agent et le dashboard partagent le **même environnement Python** ; voir [`Dockerfile`](Dockerfile).

## Démarrage rapide

```powershell
bash scripts/clone.sh                 # 1. récupérer les sources amont
Copy-Item .env.example .env           # 2. renseigner OPENAI_API_KEY
docker compose up -d --build          # 3. lancer le dashboard
#    ouvrir http://localhost:8787
```

Pour **WhatsApp** et le **GraphRAG**, suivez la procédure complète dans [`INSTALL.md`](INSTALL.md).

## Configuration

| Réglage | Où | Défaut |
|---|---|---|
| Clé OpenAI (chat + voix + RAG) | `.env` → `OPENAI_API_KEY` | — |
| Modèle de chat | [`config/config.yaml`](config/config.yaml) → `model` | `openai-api` / `gpt-5.4-mini` |
| Modèle STT | `config/config.yaml` → `stt.openai.model` | `gpt-4o-transcribe` |
| Modèle / voix TTS | `config/config.yaml` → `tts.openai.{model,voice}` | `gpt-4o-mini-tts` / `alloy` |
| Numéro(s) WhatsApp autorisé(s) | `.env` → `WHATSAPP_ALLOWED_USERS` | — |
| Serveur MCP GraphRAG | `config.yaml` → `mcp_servers.mdph.url` | `http://mcp-mdph:8000/mcp` |
| Mot de passe dashboard | `.env` → `HERMES_WEBUI_PASSWORD` | (aucun) |

`config/config.yaml` est copié dans `/data/config.yaml` **au premier démarrage** seulement. Pour
modifier ensuite, éditez `/data/config.yaml` (volume `hermes-data`) puis `docker compose restart`.

## Sécurité & coûts

- **Exposition réseau** : les ports n'écoutent que sur `127.0.0.1`. Pour un accès distant, retirez le
  préfixe `127.0.0.1` dans [`docker-compose.yml`](docker-compose.yml) **et** définissez
  `HERMES_WEBUI_PASSWORD`.
- **Données** : le GraphRAG n'ingère que du contenu **public** (respect de `robots.txt`, rate-limit).
  Les réponses sont **à titre indicatif** et ne remplacent pas un conseil juridique ou médical.
- **Coûts OpenAI** : chat, voix et indexation RAG sont facturés à l'usage. L'indexation du portail
  complet (~3 300 pages) est un batch ponctuel ; le coût par requête reste faible.

## Composants & licences

| Composant | Source | Licence |
|---|---|---|
| Hermes Agent | [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) | MIT |
| Hermes WebUI | [nesquena/hermes-webui](https://github.com/nesquena/hermes-webui) | voir dépôt |
| LightRAG | [HKUDS/LightRAG](https://github.com/HKUDS/LightRAG) | MIT |
| Pont WhatsApp | [Baileys (WhiskeySockets)](https://github.com/WhiskeySockets/Baileys) | MIT |
| Modèles IA | [OpenAI](https://platform.openai.com/) (GPT-5.x, Whisper, TTS) | — |
| Source documentaire | [Mon Parcours Handicap](https://www.monparcourshandicap.gouv.fr/) (CNSA) | données publiques |

---

## 🙏 Remerciements

Ce projet a été rendu possible par l'engagement conjoint de deux institutions.

**Capgemini** — pour le cadre d'ingénierie, l'accompagnement technique et le soutien qui ont permis de
concevoir et d'industrialiser cet assistant. Merci aux équipes qui ont porté cette initiative et cru
en la valeur d'une IA **au service de l'humain**.

**La Croix-Rouge française** — pour sa mission, son expertise de terrain auprès des personnes en
situation de handicap et en perte d'autonomie, et sa vision d'un accompagnement plus accessible.
C'est cette mission qui donne tout son sens au projet : rendre l'information officielle sur les
**droits, aides et démarches** plus simple à trouver, à comprendre et à partager — y compris par la
**voix** et depuis une **messagerie du quotidien**.

Nos remerciements vont également aux **communautés open source** (Nous Research, LightRAG,
WhiskeySockets/Baileys, et les mainteneurs de hermes-webui) sans lesquelles ce travail n'aurait pas
été possible, ainsi qu'au portail public **Mon Parcours Handicap** (CNSA) pour la qualité de
l'information mise à disposition des citoyens.

> *« Mettre la technologie au service de l'autonomie et de la dignité de chacun. »*
