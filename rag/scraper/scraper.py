#!/usr/bin/env python3
"""
Scraper du portail national « Mon Parcours Handicap » (monparcourshandicap.gouv.fr).

- Énumère les URLs via le sitemap.xml (index -> sous-sitemaps).
- Respecte robots.txt (chemins interdits) + rate-limit + User-Agent explicite.
- Extrait le contenu principal (HTML -> markdown via trafilatura) et le texte des PDF liés.
- Écrit un fichier .md par page dans OUTPUT_DIR, avec un frontmatter `source_url`
  (repris ensuite comme citation dans les réponses de l'agent).

Sortie destinée au dossier d'entrée de LightRAG (volume partagé).
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura
from pypdf import PdfReader

BASE = "https://www.monparcourshandicap.gouv.fr"
SITEMAP = f"{BASE}/sitemap.xml"
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "/app/data/inputs"))
USER_AGENT = os.getenv(
    "SCRAPER_USER_AGENT",
    "CapgeminiHermesBot/1.0 (+RAG documentaire handicap; contact: admin@local)",
)
RATE_LIMIT_S = float(os.getenv("SCRAPER_RATE_LIMIT_S", "1.0"))
MAX_PAGES = int(os.getenv("SCRAPER_MAX_PAGES", "0"))  # 0 = illimité (utile pour un POC)
TIMEOUT = httpx.Timeout(30.0)

# Chemins interdits par robots.txt (préfixes) + motifs de paramètres de filtre.
ROBOTS_DISALLOW_PREFIXES = (
    "/node/",
    "/recherche",
    "/annuaire",
    "/actualites",
    "/temoignages",
)
FILTER_PARAM_RE = re.compile(r"[?&]f\[")

SM_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def log(msg: str) -> None:
    print(f"[scraper] {msg}", flush=True)


def allowed(url: str) -> bool:
    """Applique les règles robots.txt du portail."""
    path = urlparse(url).path
    if any(path.startswith(p) for p in ROBOTS_DISALLOW_PREFIXES):
        return False
    if FILTER_PARAM_RE.search(url):
        return False
    return urlparse(url).netloc.endswith("monparcourshandicap.gouv.fr")


def fetch(client: httpx.Client, url: str) -> httpx.Response | None:
    try:
        r = client.get(url, follow_redirects=True)
        r.raise_for_status()
        return r
    except Exception as e:  # noqa: BLE001
        log(f"WARN fetch {url}: {e}")
        return None


def collect_sitemap_urls(client: httpx.Client) -> list[str]:
    """Sitemap index -> sous-sitemaps -> URLs de pages."""
    urls: list[str] = []
    root_resp = fetch(client, SITEMAP)
    if not root_resp:
        return urls
    root = ET.fromstring(root_resp.text)
    sub_sitemaps = [loc.text for loc in root.findall(".//sm:sitemap/sm:loc", SM_NS) if loc.text]
    if not sub_sitemaps:  # déjà un urlset
        sub_sitemaps = [SITEMAP]
    for sm in sub_sitemaps:
        time.sleep(RATE_LIMIT_S)
        resp = fetch(client, sm)
        if not resp:
            continue
        tree = ET.fromstring(resp.text)
        for loc in tree.findall(".//sm:url/sm:loc", SM_NS):
            if loc.text and allowed(loc.text):
                urls.append(loc.text)
    # Dédup en préservant l'ordre
    seen: set[str] = set()
    deduped = [u for u in urls if not (u in seen or seen.add(u))]
    log(f"{len(deduped)} URLs autorisées collectées depuis le sitemap")
    return deduped


def slug_for(url: str) -> str:
    path = urlparse(url).path.strip("/").replace("/", "_") or "index"
    digest = hashlib.sha1(url.encode()).hexdigest()[:8]
    return f"{path}_{digest}"[:120]


def write_doc(url: str, title: str, text: str) -> None:
    if not text or len(text.strip()) < 80:
        return
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    fpath = OUTPUT_DIR / f"{slug_for(url)}.md"
    frontmatter = f"---\nsource_url: {url}\ntitle: {title or ''}\n---\n\n"
    fpath.write_text(frontmatter + text.strip() + "\n", encoding="utf-8")


def extract_pdf(client: httpx.Client, url: str) -> None:
    resp = fetch(client, url)
    if not resp:
        return
    tmp = Path("/tmp") / (slug_for(url) + ".pdf")
    tmp.write_bytes(resp.content)
    try:
        reader = PdfReader(str(tmp))
        text = "\n\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception as e:  # noqa: BLE001
        log(f"WARN pdf {url}: {e}")
        return
    finally:
        tmp.unlink(missing_ok=True)
    write_doc(url, Path(urlparse(url).path).name, text)


def extract_html(client: httpx.Client, url: str, html: str) -> list[str]:
    """Extrait le contenu principal et renvoie les liens PDF découverts."""
    md = trafilatura.extract(
        html, output_format="markdown", include_links=False, favor_recall=True, url=url
    )
    meta = trafilatura.extract_metadata(html)
    title = getattr(meta, "title", "") if meta else ""
    if md:
        write_doc(url, title, md)
    pdfs = re.findall(r'href=["\']([^"\']+\.pdf)["\']', html, flags=re.IGNORECASE)
    return [urljoin(url, p) for p in pdfs]


def main() -> int:
    log(f"Sortie: {OUTPUT_DIR} | rate={RATE_LIMIT_S}s | max_pages={MAX_PAGES or 'illimité'}")
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9"}
    with httpx.Client(headers=headers, timeout=TIMEOUT) as client:
        urls = collect_sitemap_urls(client)
        if MAX_PAGES:
            urls = urls[:MAX_PAGES]
        pdf_seen: set[str] = set()
        n_pages = 0
        for i, url in enumerate(urls, 1):
            time.sleep(RATE_LIMIT_S)
            resp = fetch(client, url)
            if not resp:
                continue
            ctype = resp.headers.get("content-type", "")
            if "pdf" in ctype or url.lower().endswith(".pdf"):
                extract_pdf(client, url)
                n_pages += 1
                continue
            if "html" not in ctype:
                continue
            pdf_links = extract_html(client, url, resp.text)
            n_pages += 1
            for pdf in pdf_links:
                if pdf not in pdf_seen and allowed(pdf):
                    pdf_seen.add(pdf)
                    time.sleep(RATE_LIMIT_S)
                    extract_pdf(client, pdf)
            if i % 25 == 0:
                log(f"{i}/{len(urls)} pages traitées…")
        log(f"Terminé: {n_pages} pages + {len(pdf_seen)} PDF écrits dans {OUTPUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
