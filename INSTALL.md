# Procédure d'installation — Capgemini Hermes

Guide pas-à-pas pour installer, de zéro, l'assistant **Hermes** (chat + voix + WhatsApp) et sa base
documentaire **GraphRAG « Mon Parcours Handicap »**. Suivez les étapes dans l'ordre : chaque bloc est
autonome et vérifiable avant de passer au suivant.

> Les commandes sont données pour **PowerShell (Windows)**. Sous macOS/Linux (bash), remplacez
> `$env:VAR="x"; cmd` par `VAR=x cmd`. Les commandes `docker compose` sont identiques partout.

---

## 0. Prérequis

- **Docker Desktop** (moteur Linux) + **Docker Compose** — testé avec Docker 29 / Compose v5.
- **Git**.
- Une **clé API OpenAI** (`sk-…`) avec accès aux modèles GPT-5.x, Whisper et TTS.
- ~2 Go d'espace disque (images) ; **aucun GPU requis** (toute l'inférence est déportée sur OpenAI).
- Pour WhatsApp : un smartphone avec l'app WhatsApp.

Vérifiez Docker :
```powershell
docker --version
docker compose version
```

---

## 1. Récupérer le projet et ses sources

Le dépôt embarque la configuration ; les codes sources amont (agent Hermes + dashboard) sont
récupérés par un script (ils sont volumineux et non versionnés).

```powershell
cd "C:\Users\<vous>\Capgemini Hermes"     # dossier du projet
bash scripts/clone.sh                      # clone hermes-agent/ et hermes-webui/
```

`scripts/clone.sh` clone (ou met à jour) :
- `hermes-agent/` — l'agent [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent)
- `hermes-webui/` — le dashboard [nesquena/hermes-webui](https://github.com/nesquena/hermes-webui)

---

## 2. Configurer la clé OpenAI

```powershell
Copy-Item .env.example .env
# Éditez .env :  OPENAI_API_KEY=sk-...
```

C'est **la seule clé nécessaire** : elle sert au chat, au STT (Whisper), au TTS, au GraphRAG et au
gateway WhatsApp.

---

## 3. Lancer le dashboard (chat + voix)

```powershell
docker compose up -d --build
```

Ouvrez **http://localhost:8787**. Le menu déroulant des modèles doit se remplir (preuve que la clé
fonctionne). Envoyez un message : Hermes répond via **gpt-5.4-mini**.

**Vérification voix :**
1. **Speech-to-Text** — cliquez sur le **micro** du composer, parlez : la transcription Whisper
   apparaît. (Dans *Settings → Voice*, choisissez le backend serveur pour forcer Whisper.)
2. **Text-to-Speech** — *Settings → Voice → TTS Engine → **OpenAI***, puis lisez une réponse.

> **Modèle de chat** : `gpt-5.4-mini` (raisonnement) via le provider `openai-api`. Ce choix est
> important : Hermes utilise l'**API Responses** d'OpenAI (contenu de raisonnement chiffré), que les
> modèles `gpt-4o` ne supportent pas. Voir [`config/config.yaml`](config/config.yaml).

---

## 4. Connecter WhatsApp (optionnel)

Le service `hermes-gateway` relie Hermes à WhatsApp via le pont **Baileys** (compte personnel,
appairage par QR — pas de compte Meta Business ni de webhook public). Il est sous le profil
`whatsapp` et ne démarre pas par défaut.

**4a. Autoriser votre numéro** — dans `.env` :
```
WHATSAPP_ALLOWED_USERS=33XXXXXXXXX      # indicatif + numéro, sans +
```

**4b. Appairer (une seule fois), dans un terminal interactif :**
```powershell
docker compose run --rm -it hermes-gateway pair
```
Un **QR code** s'affiche. Sur le téléphone : **WhatsApp → Réglages → Appareils connectés →
Connecter un appareil**, scannez-le. La session est persistée dans `/data/whatsapp/session`.

**4c. Démarrer le gateway :**
```powershell
docker compose --profile whatsapp up -d
docker compose logs -f hermes-gateway     # doit afficher « Bridge ready (status: connected) »
```

Écrivez à Hermes dans votre discussion **« Vous »** (mode `self-chat` par défaut) : il répond.

> ⚠️ Pont **non-officiel** (compte perso) : pratique pour tester, mais hors CGU WhatsApp. Pour la
> production, utilisez l'API **WhatsApp Business Cloud** (adaptateur `whatsapp_cloud`).

---

## 5. Base documentaire GraphRAG « Mon Parcours Handicap » (optionnel)

Branche une base de connaissances (droits, aides, démarches handicap) issue du portail officiel
[monparcourshandicap.gouv.fr](https://www.monparcourshandicap.gouv.fr/). Hermes obtient l'outil
`rechercher_handicap` et répond en citant les sources — en chat **et** en WhatsApp.

**5a. Démarrer le moteur RAG + le proxy MCP :**
```powershell
docker compose --profile rag up -d --build
```

**5b. Scraper le portail** (POC : limitez le nombre de pages ; `0` = tout le portail, ~3 300 pages) :
```powershell
$env:SCRAPER_MAX_PAGES="15"
docker compose --profile rag-scrape run --rm --build mdph-scraper
```

**5c. Indexer** (LightRAG scanne le dossier d'entrée et construit le graphe d'entités) :
```powershell
Invoke-WebRequest -Uri "http://localhost:9621/documents/scan" -Method POST
# Suivre l'avancement (attendre "busy":false) :
Invoke-WebRequest -Uri "http://localhost:9621/documents/pipeline_status" | Select-Object -Expand Content
```

**5d. Enregistrer le serveur MCP dans Hermes** — ajoutez dans `/data/config.yaml` (volume `hermes-data`) :
```yaml
mcp_servers:
  mdph:
    url: "http://mcp-mdph:8000/mcp"
    timeout: 180
    connect_timeout: 60
```
puis redémarrez le conteneur : `docker compose restart hermes`.

**5e. Vérifier :**
```powershell
docker compose exec hermes hermes mcp test mdph      # -> ✓ Connected, tool rechercher_handicap
docker compose exec hermes hermes chat --query "Existe-t-il une aide juridique gratuite pour les personnes en situation de handicap ?"
```
Hermes doit appeler `rechercher_handicap` et répondre **en citant une URL** de `monparcourshandicap.gouv.fr`.

> **Prérequis déjà inclus** : l'image Hermes embarque l'extra Python `[mcp]` (client MCP
> streamable-HTTP). LightRAG et le proxy réutilisent `OPENAI_API_KEY` du `.env`.

---

## 6. Exploitation

```powershell
docker compose ps                         # état des services
docker compose logs -f <service>          # suivre les logs
docker compose restart <service>          # redémarrer
docker compose --profile whatsapp --profile rag down     # tout arrêter (garde les volumes)
docker compose down -v                    # arrêter + EFFACER l'état (config, sessions, index RAG)
```

**Rafraîchir la base RAG** : relancez 5b (sans limite) puis 5c.

---

## Dépannage rapide

| Symptôme | Cause probable / correctif |
|---|---|
| Le dropdown modèles reste vide | `OPENAI_API_KEY` absente/invalide dans `.env` → corrigez, `docker compose up -d`. |
| WhatsApp « Unauthorized user » | Numéro non autorisé → `WHATSAPP_ALLOWED_USERS` dans `.env`, ou approuvez le code de pairing : `docker compose exec hermes hermes pairing approve whatsapp <CODE>`. |
| Réponses `HTTP 401 openrouter` | Modèle mal routé → `model.provider: openai-api` dans `config.yaml`. |
| `Encrypted content is not supported` | Modèle non-raisonnement → utilisez `gpt-5.4-mini` (pas `gpt-4o`). |
| MCP `requires HTTP transport / mcp not available` | Extra `[mcp]` manquant → déjà corrigé dans le `Dockerfile` (rebuild). |
| Docker inaccessible depuis Git Bash | Utilisez **PowerShell** pour les commandes `docker` (limitation du named pipe). |
