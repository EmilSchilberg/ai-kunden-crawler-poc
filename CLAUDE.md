# CLAUDE.md - AI Kunden Crawler

> For workspace-level context, see the root [`../CLAUDE.md`](../CLAUDE.md).

## Project Overview

B2B lead crawler for finding potential customers for an AI-powered babycam breath monitoring product. The crawler searches for baby monitor manufacturers, OEMs, and relevant retailers across different regions who could license the AI technology.

## Tech Stack

- **Python 3.11+** with uv for package management
- **Anthropic Claude API** (claude-sonnet-4-20250514) for page analysis and query optimization
- **SerpAPI** for Google search results
- **httpx** + BeautifulSoup4 for web scraping
- **python-dotenv** for environment configuration

## Project Structure

```
├── main.py           # CLI entry point with argparse
├── orchestrator.py   # Main crawl loop, query management, result processing
├── claude_clients.py # ClaudeAnalyst and ClaudeCritic classes for AI analysis
├── serp_client.py    # SerpAPI wrapper with region config and marketplace filtering
├── fetcher.py        # HTTP fetching and HTML parsing
├── state.py          # State management, data classes, CSV export
├── crawler_state/    # Persisted state and CSV exports (gitignored)
├── pyproject.toml    # Dependencies
└── .env              # API keys (ANTHROPIC_API_KEY, SERPAPI_KEY)
```

## Commands

```bash
# Install dependencies
uv sync

# Run crawler (standard mode - searches for manufacturers)
uv run python main.py

# Run with specific region
uv run python main.py --region DACH|EU|NA|ASIA

# Run in marketplace mode (searches B2B platforms like Alibaba, WLW)
uv run python main.py --marketplace

# Show current status
uv run python main.py --status

# Reset all state and start fresh
uv run python main.py --reset
```

## Key Concepts

### Business Model Classification
- **manufacturer/oem/odm**: Primary targets - companies that design/produce baby monitors
- **competitor**: Already has AI breath monitoring (track but not a customer)
- **relevant_retailer**: Sells under own brand (secondary target)
- **marketplace/distributor/software/other**: Not relevant

### Dual-Agent System
1. **ClaudeAnalyst**: Analyzes pages, classifies companies, suggests queries
2. **ClaudeCritic**: Validates queries and analysis results, prevents duplicates

### Regions
- **DACH**: Germany, Austria, Switzerland (German + English queries)
- **EU**: European Union (English queries)
- **NA**: North America (English queries)
- **ASIA**: Asia with focus on OEM/ODM/Factory (English queries, China-focused)

### State Management
- State persisted to `crawler_state/state.json`
- CSV exports for manufacturers, retailers, competitors, marketplace_leads
- Query history with success scores tracked per region
- Deduplication via checked_domains and checked_marketplace_urls sets

## Environment Variables

```
ANTHROPIC_API_KEY=sk-ant-...
SERPAPI_KEY=...
```

## Architecture Notes

- Orchestrator runs max 50 queries per session
- Every 5 queries, analyst suggests new queries based on results
- Critic validates queries before execution (rejects duplicates, suggests improvements)
- Critic also validates analysis results (adjusts scores, flags misclassifications)
- Consumer marketplaces (Amazon, eBay, AliExpress) are blocked
- B2B marketplaces (Alibaba, WLW, Europages) handled in separate marketplace mode
