# AI Kunden Crawler

## Overview

Intelligenter B2B-Lead-Crawler zur Identifikation potenzieller Kunden fuer ein AI-basiertes kontaktloses Atem-Monitoring-Produkt fuer Babykameras. Nutzt ein Dual-Agent-System (Claude Analyst + Critic) fuer Webseitenanalyse und Suchstrategie-Optimierung.

## Prerequisites

- Python 3.11+
- uv (Package Manager)
- Anthropic API Key (`ANTHROPIC_API_KEY`)
- SerpAPI Key (`SERPAPI_KEY`)

## Quick Start

```bash
# Abhaengigkeiten installieren
uv sync

# Standard-Crawl starten
uv run python main.py

# Regionaler Crawl
uv run python main.py --region DACH|EU|NA|ASIA

# Marketplace-Modus (Alibaba, WLW, etc.)
uv run python main.py --marketplace

# Status anzeigen
uv run python main.py --status

# Zuruecksetzen
uv run python main.py --reset
```

## Konfiguration

```
ANTHROPIC_API_KEY=sk-ant-...
SERPAPI_KEY=...
```

## Regionen & Marktplaetze

| Region | Laender | Marktplaetze |
|--------|---------|-------------|
| DACH | Deutschland, Oesterreich, Schweiz | wlw.de, wlw.at, wlw.ch |
| EU | Europaeische Union | europages.com, kompass.com |
| NA | Nordamerika | thomasnet.com |
| ASIA | Asien (China-Fokus) | alibaba.com, made-in-china.com, globalsources.com |

## Tech Stack

| Technologie | Zweck |
|-------------|-------|
| Python 3.11+ | Sprache |
| Anthropic Claude | Seitenanalyse + Suchoptimierung |
| SerpAPI | Google-Suchergebnisse |
| httpx + BeautifulSoup4 | Web Scraping |
| python-dotenv | Konfiguration |

## Architektur

### Dual-Agent-System
1. **ClaudeAnalyst** — Analysiert Webseiten, klassifiziert Unternehmen, schlaegt Queries vor
2. **ClaudeCritic** — Validiert Queries und Analyseergebnisse, verhindert Duplikate

### Geschaeftsmodell-Klassifikation
- `manufacturer/oem/odm` — Primaere Ziele
- `competitor` — Bereits mit AI Atemmonitoring (Tracking)
- `relevant_retailer` — Sekundaere Ziele
- `marketplace/distributor/software/other` — Nicht relevant

### State Management
- State persistiert in `crawler_state/state.json`
- CSV-Exporte fuer Manufacturers, Retailers, Competitors, Marketplace Leads
- Query-History mit Erfolgs-Scores pro Region
