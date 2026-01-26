# AI Kunden Crawler

Ein intelligenter B2B-Lead-Crawler zur Identifikation potenzieller Kunden für ein AI-basiertes Babycam-Atemüberwachungsprodukt. Der Crawler nutzt Claude AI für die Analyse von Webseiten und die Optimierung von Suchstrategien.

## Funktionsweise

Der Crawler sucht systematisch nach Babyphone- und Babykamera-Herstellern, die als potenzielle B2B-Kunden für eine AI-Atemüberwachungslizenz in Frage kommen. Er verwendet ein Dual-Agent-System:

1. **ClaudeAnalyst**: Analysiert gefundene Webseiten, klassifiziert Unternehmen und schlägt neue Suchbegriffe vor
2. **ClaudeCritic**: Validiert Suchanfragen und Analyseergebnisse, verhindert Duplikate und korrigiert Fehlklassifizierungen

## Features

- **Multi-Region-Support**: DACH, EU, Nordamerika, Asien
- **Zwei Suchmodi**: Standard (direkte Herstellersuche) und Marketplace (B2B-Plattformen)
- **Intelligente Query-Optimierung**: Lernt aus erfolgreichen/gescheiterten Suchen
- **Automatische Klassifizierung**: Unterscheidet Hersteller, OEMs, Retailer und Konkurrenten
- **Persistenter State**: Sitzungsübergreifende Speicherung aller Ergebnisse
- **CSV-Export**: Automatischer Export aller Leads in CSV-Dateien

## Installation

### Voraussetzungen

- Python 3.11 oder höher
- [uv](https://github.com/astral-sh/uv) Package Manager
- Anthropic API Key
- SerpAPI Key

### Setup

```bash
# Repository klonen
git clone <repository-url>
cd "ai kunden crawler"

# Dependencies installieren
uv sync

# Umgebungsvariablen konfigurieren
cp .env.example .env
# .env bearbeiten und API-Keys eintragen
```

### Umgebungsvariablen

Erstelle eine `.env`-Datei im Projektverzeichnis:

```env
ANTHROPIC_API_KEY=sk-ant-api03-...
SERPAPI_KEY=...
```

## Verwendung

### Grundlegende Befehle

```bash
# Standard-Crawl in der DACH-Region
uv run python main.py

# Crawl in einer bestimmten Region
uv run python main.py --region EU
uv run python main.py --region NA
uv run python main.py --region ASIA

# Marketplace-Modus (durchsucht B2B-Plattformen)
uv run python main.py --marketplace
uv run python main.py --marketplace --region ASIA

# Aktuellen Status anzeigen
uv run python main.py --status

# Alle Daten löschen und neu starten
uv run python main.py --reset
```

### Regionen

| Region | Beschreibung | Sprachen | Fokus |
|--------|--------------|----------|-------|
| **DACH** | Deutschland, Österreich, Schweiz | Deutsch, Englisch | Lokale Hersteller |
| **EU** | Europäische Union | Englisch | Europäische Produzenten |
| **NA** | Nordamerika (USA, Kanada) | Englisch | Amerikanische Hersteller |
| **ASIA** | Asien (China, Taiwan, etc.) | Englisch | OEM/ODM-Fabriken |

### Suchmodi

#### Standard-Modus
Sucht direkt nach Herstellerwebseiten mit Begriffen wie:
- "Babyphone Hersteller OEM"
- "baby monitor manufacturer Germany"
- "infant monitor OEM factory China"

#### Marketplace-Modus
Durchsucht B2B-Plattformen nach Herstellerlisten:
- **DACH**: wlw.de, wlw.at, wlw.ch
- **EU**: europages.com, kompass.com
- **NA**: thomasnet.com
- **ASIA**: alibaba.com, made-in-china.com, globalsources.com

## Unternehmensklassifizierung

Der Crawler klassifiziert gefundene Unternehmen in folgende Kategorien:

| Kategorie | Beschreibung | Relevanz |
|-----------|--------------|----------|
| **manufacturer** | Entwickelt und produziert eigene Babycam-Hardware | Primäres Ziel |
| **oem** | Original Equipment Manufacturer | Primäres Ziel |
| **odm** | Original Design Manufacturer | Primäres Ziel |
| **relevant_retailer** | Verkauft unter eigener Marke (White-Label) | Sekundäres Ziel |
| **competitor** | Hat bereits eigene AI-Atemüberwachung | Tracking |
| **marketplace** | Reine Verkaufsplattform | Nicht relevant |
| **distributor** | Großhändler fremder Marken | Nicht relevant |
| **software** | Reine App-Anbieter ohne Hardware | Nicht relevant |

## Ausgabe

### Verzeichnisstruktur

Nach dem Crawlen werden alle Ergebnisse im `crawler_state/`-Verzeichnis gespeichert:

```
crawler_state/
├── state.json              # Vollständiger State (für Fortsetzung)
├── results.json            # Alle Ergebnisse als JSON
├── manufacturers.csv       # Hersteller-Leads
├── retailers.csv           # Retailer-Leads
├── competitors.csv         # Identifizierte Konkurrenten
├── marketplace_leads.csv   # Leads aus Marketplace-Suchen
├── marketplace_ratings.csv # Bewertung der B2B-Plattformen
└── query_history.csv       # Historie aller Suchanfragen
```

### CSV-Felder

Die exportierten CSV-Dateien enthalten folgende Informationen:

| Feld | Beschreibung |
|------|--------------|
| `name` | Firmenname |
| `domain` | Website-Domain |
| `country` | Land (falls erkannt) |
| `categories` | Produktkategorien |
| `business_model` | Klassifizierung |
| `products` | Gefundene Produkte |
| `contact` | Kontaktinformationen |
| `relevance_score` | Relevanz-Score (1-10) |
| `reasoning` | Begründung der Klassifizierung |
| `source_url` | Ursprungs-URL |
| `found_at` | Zeitstempel |

## Architektur

### Komponenten

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   main.py   │────▶│ Orchestrator │────▶│ StateManager│
└─────────────┘     └──────────────┘     └─────────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌──────────┐
        │SerpClient│ │PageFetcher│ │Claude AI │
        └──────────┘ └──────────┘ └──────────┘
                                        │
                              ┌─────────┴─────────┐
                              ▼                   ▼
                        ┌──────────┐        ┌──────────┐
                        │ Analyst  │        │  Critic  │
                        └──────────┘        └──────────┘
```

### Ablauf einer Session

1. **Initialisierung**: State laden, Query-Queue aufbauen
2. **Query-Validierung**: Critic prüft jede Query vor Ausführung
3. **Suche**: SerpAPI führt Google-Suche durch
4. **Filterung**: Consumer-Marketplaces und irrelevante Domains werden ausgeschlossen
5. **Fetch**: Webseite wird abgerufen und geparst
6. **Analyse**: Analyst klassifiziert das Unternehmen
7. **Validierung**: Critic überprüft die Analyse
8. **Speicherung**: Ergebnis wird persistiert
9. **Iteration**: Alle 5 Queries schlägt Analyst neue Suchbegriffe vor

### Konfiguration

| Parameter | Wert | Beschreibung |
|-----------|------|--------------|
| Max Queries pro Session | 50 | Begrenzung der API-Aufrufe |
| Query-Vorschläge | alle 5 Queries | Frequenz neuer Suchbegriffe |
| Fetch Timeout | 15s | Timeout für Webseitenabruf |
| Max Content | 12.000 Zeichen | Limit für Analyse |
| Claude Model | claude-sonnet-4-20250514 | Verwendetes AI-Modell |

## Blockierte Domains

### Consumer-Marketplaces (immer blockiert)
- amazon.com/de/co.uk/fr/it/es
- ebay.com/de/co.uk
- aliexpress.com
- wish.com

### Soziale Medien & Sonstiges (immer blockiert)
- reddit.com, wikipedia.org, youtube.com
- facebook.com, instagram.com, twitter.com/x.com
- linkedin.com, pinterest.com, tiktok.com, quora.com

## Tipps für effektives Crawling

1. **Regionen nacheinander**: Starte mit DACH, dann EU, dann NA/ASIA
2. **Marketplace-Modus für Asien**: Besonders effektiv für OEM/ODM-Suche
3. **Status regelmäßig prüfen**: `--status` zeigt erfolgreiche Query-Muster
4. **Erkenntnisse nutzen**: Der Crawler lernt aus erfolgreichen Suchen
5. **Sessions aufteilen**: Mehrere kürzere Sessions sind besser als eine lange

## Troubleshooting

### "SERPAPI_KEY nicht gesetzt"
```bash
# Prüfe .env-Datei
cat .env
# Stelle sicher, dass SERPAPI_KEY=... gesetzt ist
```

### "ANTHROPIC_API_KEY" Fehler
```bash
# Prüfe API-Key
echo $ANTHROPIC_API_KEY
# Oder in .env setzen
```

### Keine neuen Ergebnisse
- Prüfe mit `--status`, wie viele Domains bereits geprüft wurden
- Wechsle die Region oder den Modus
- Nutze `--reset` für einen Neustart (Achtung: löscht alle Daten)

### Rate Limiting
- SerpAPI und Anthropic haben Rate Limits
- Der Crawler wartet automatisch 1 Sekunde zwischen Queries
- Bei Problemen: Session beenden und später fortsetzen

## Lizenz

Proprietär - Nur für internen Gebrauch.

## Kontakt

Bei Fragen oder Problemen wende dich an den Projektverantwortlichen.
