import os
import json
import re
from anthropic import Anthropic
from dataclasses import dataclass


def extract_json(text: str) -> dict:
    text = text.strip()
    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    match = re.search(r'\{[^{}]*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find('{')
        end = text.rfind('}') + 1
        if start != -1 and end > start:
            return json.loads(text[start:end])
        raise


@dataclass
class AnalysisResult:
    is_relevant: bool
    name: str
    country: str
    categories: list[str]
    business_model: str
    products: list[str]
    contact: str
    relevance_score: int
    reasoning: str


@dataclass
class QueryDecision:
    approved: bool
    reason: str
    improved_query: str


@dataclass
class NextQueryResult:
    should_continue: bool
    next_queries: list[str]
    reasoning: str
    insight: str


class ClaudeAnalyst:
    def __init__(self, api_key: str = None):
        self.client = Anthropic(api_key=api_key or os.getenv("ANTHROPIC_API_KEY"))
        self.model = "claude-sonnet-4-20250514"

    def analyze_page(self, url: str, title: str, content: str, region: str = "DACH",
                     is_marketplace_listing: bool = False) -> AnalysisResult:
        context = ""
        if is_marketplace_listing:
            context = """
WICHTIG: Dies ist ein Listing auf einem B2B-Marktplatz. Extrahiere die Informationen des 
GELISTETEN UNTERNEHMENS (nicht des Marktplatzes selbst). Der Firmenname, Produkte und 
Kontaktdaten beziehen sich auf den Hersteller/Anbieter im Listing."""

        prompt = f"""Analysiere diese Webseite und bestimme, ob es sich um einen potenziellen B2B-Kunden für ein AI-Babycam-Atemüberwachungsprodukt handelt.
{context}
URL: {url}
Titel: {title}
Inhalt: {content[:12000]}

Zielregion: {region}

KLASSIFIZIERUNG:

1. **competitor**: Hat BEREITS eigene AI-Atemüberwachung oder ähnliche Technologie im Produkt
   → Interessant zu tracken, aber KEIN Kunde (würde unsere Technologie nicht kaufen)

2. **manufacturer/oem/odm**: Entwickelt und produziert eigene Babycam/Babymonitor-Hardware
   → PRIMÄRER Zielkunde für B2B AI-Lizenzierung

3. **relevant_retailer**: Verkauft Babycams unter EIGENER MARKE (White-Label/Private-Label)
   → SEKUNDÄRER Zielkunde (hat Produktverantwortung, könnte Features einkaufen)

NICHT RELEVANT (is_relevant=false):
- **marketplace**: Reine Verkaufsplattformen (Amazon, Alibaba selbst)
- **distributor**: Großhändler fremder Marken
- **software**: Reine App-Anbieter ohne Hardware
- **other**: Blogs, Testseiten, Behörden, etc.

Antworte ausschließlich in diesem JSON-Format:
{{
    "is_relevant": true/false,
    "name": "Firmenname",
    "country": "Land oder null",
    "categories": ["babycam", "babymonitor", ...],
    "business_model": "competitor|manufacturer|oem|odm|relevant_retailer|marketplace|distributor|software|other",
    "products": ["Produkt1", "Produkt2"],
    "contact": "Kontaktinfo falls sichtbar oder null",
    "relevance_score": 1-10,
    "reasoning": "Kurze Begründung, insbesondere warum dieser business_model-Typ"
}}

SCORING-GUIDELINES:
- competitor: Score 5-7 (interessant zu wissen, aber kein Verkaufspotential)
- manufacturer mit vielen Babycam-Produkten: Score 8-10
- manufacturer mit wenigen/alten Produkten: Score 6-7
- relevant_retailer mit Eigenmarke: Score 6-8
- Wenn bereits AI-Features vorhanden: Eher competitor, Score reduzieren"""

        resp = self.client.messages.create(
            model=self.model,
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}]
        )

        text = resp.content[0].text
        data = extract_json(text)

        return AnalysisResult(
            is_relevant=data.get("is_relevant", False),
            name=data.get("name", ""),
            country=data.get("country"),
            categories=data.get("categories", []),
            business_model=data.get("business_model", "other"),
            products=data.get("products", []),
            contact=data.get("contact"),
            relevance_score=data.get("relevance_score", 1),
            reasoning=data.get("reasoning", "")
        )

    def suggest_next_queries(self, state_summary: str, last_query: str, last_results_summary: str,
                             region: str) -> NextQueryResult:
        prompt = f"""Du planst Suchqueries um B2B-Kunden für AI-Babycam-Atemüberwachung zu finden.

Zielregion: {region}
- DACH: Deutschland, Österreich, Schweiz - nutze deutsche UND englische Queries
- EU: Europäische Union - nutze englische Queries, ggf. lokale Sprachen
- NA: Nordamerika (USA, Kanada) - englische Queries
- ASIA: Asien (China, Japan, Korea, Taiwan) - englische Queries, Fokus auf OEM/ODM/Factory

Bisheriger Stand:
{state_summary}

Letzte Query: {last_query}
Ergebnisse der letzten Query: {last_results_summary}

Entscheide:
1. Lohnt es sich in dieser Region weiterzusuchen?
2. Wenn ja, welche 3-5 neuen Queries wären sinnvoll für {region}?
3. Was hast du aus den letzten Ergebnissen gelernt?

Antworte ausschließlich in diesem JSON-Format:
{{
    "should_continue": true/false,
    "next_queries": ["query1", "query2", ...],
    "reasoning": "Warum weitermachen oder aufhören",
    "insight": "Was wir gelernt haben (für zukünftige Sessions)"
}}"""

        resp = self.client.messages.create(
            model=self.model,
            max_tokens=800,
            messages=[{"role": "user", "content": prompt}]
        )

        text = resp.content[0].text
        data = extract_json(text)

        return NextQueryResult(
            should_continue=data.get("should_continue", False),
            next_queries=data.get("next_queries", []),
            reasoning=data.get("reasoning", ""),
            insight=data.get("insight", "")
        )


class ClaudeCritic:
    def __init__(self, api_key: str = None):
        self.client = Anthropic(api_key=api_key or os.getenv("ANTHROPIC_API_KEY"))
        self.model = "claude-sonnet-4-20250514"

    def validate_query(self, query: str, executed_queries: list[str], insights: list[str],
                       failed_queries: list[str], successful_patterns: list[str]) -> QueryDecision:
        prompt = f"""Prüfe diese Suchquery für die Suche nach B2B-Babycam-Herstellern.

Query: {query}

Bereits ausgeführte Queries:
{chr(10).join(executed_queries[-20:])}

GESCHEITERTE Queries (0 relevante Treffer - NICHT wiederholen oder ähnliche vermeiden):
{chr(10).join(failed_queries[-10:]) or 'keine'}

ERFOLGREICHE Query-Muster (haben relevante Treffer geliefert - als Inspiration nutzen):
{chr(10).join(successful_patterns) or 'keine'}

Bisherige Erkenntnisse:
{chr(10).join(insights[-10:]) or 'keine'}

Prüfe:
1. Ist die Query zu ähnlich zu einer GESCHEITERTEN Query? Wenn ja, ablehnen oder stark anpassen.
2. Ist sie zu ähnlich zu bereits ausgeführten Queries?
3. Nutzt sie Muster aus erfolgreichen Queries?
4. Ist sie zu breit oder zu eng?
5. Passt sie zum B2B-Ziel (Hersteller, nicht Händler)?

WICHTIG: Keine komplexen Suchoperatoren (OR, Anführungszeichen, Minus) verwenden - einfache Keywords funktionieren besser.

Antworte ausschließlich in diesem JSON-Format:
{{
    "approved": true/false,
    "reason": "Begründung",
    "improved_query": "Verbesserte Query falls nicht approved, sonst leer"
}}"""

        resp = self.client.messages.create(
            model=self.model,
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}]
        )

        text = resp.content[0].text
        data = extract_json(text)

        return QueryDecision(
            approved=data.get("approved", True),
            reason=data.get("reason", ""),
            improved_query=data.get("improved_query", "")
        )

    def validate_analysis(self, analysis: AnalysisResult, url: str) -> tuple[bool, str, int | None]:
        prompt = f"""Prüfe diese Analyse eines potenziellen B2B-Kunden für AI-Babycam-Atemüberwachung.

URL: {url}
Analyse:
- Name: {analysis.name}
- Land: {analysis.country}
- Business Model: {analysis.business_model}
- Kategorien: {analysis.categories}
- Produkte: {analysis.products}
- Relevanz-Score: {analysis.relevance_score}
- Begründung: {analysis.reasoning}

Kritische Prüfung:

1. **Competitor-Check**: Hat das Unternehmen BEREITS eigene AI/ML-basierte Atemüberwachung?
   → Wenn ja: sollte als "competitor" klassifiziert sein, Score 5-7

2. **Business-Model korrekt?**
   - manufacturer/oem/odm = entwickelt/produziert selbst Hardware
   - relevant_retailer = verkauft unter EIGENER Marke, hat Produktverantwortung
   - marketplace/distributor = verkauft FREMDE Marken (sollte NICHT relevant sein)

3. **Score angemessen?**
   - Etablierter Hersteller mit Babycam-Portfolio: 8-10
   - Kleiner/neuer Hersteller: 6-7
   - Competitor (hat bereits AI): 5-7
   - Retailer: 6-8

4. **Widersprüche?** Stimmen Klassifizierung und Begründung überein?

Antworte ausschließlich in diesem JSON-Format:
{{
    "valid": true/false,
    "concern": "Bedenken falls vorhanden, sonst leer",
    "adjusted_score": null oder neue Zahl 1-10 falls Score angepasst werden sollte,
    "should_be_competitor": true/false
}}"""

        resp = self.client.messages.create(
            model=self.model,
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}]
        )

        text = resp.content[0].text
        data = extract_json(text)

        adjusted = data.get("adjusted_score")
        concern = data.get("concern", "")

        if data.get("should_be_competitor"):
            concern = f"Sollte als Competitor klassifiziert sein. {concern}"

        return data.get("valid", True), concern, adjusted