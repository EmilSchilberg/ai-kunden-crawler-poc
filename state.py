import json
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Optional
import csv


@dataclass
class MarketplaceEval:
    name: str
    domain: str
    region: str
    total_listings_found: int = 0
    relevant_manufacturers: int = 0
    quality_score: float = 0.0
    last_searched: Optional[str] = None
    notes: str = ""


@dataclass
class QueryResult:
    query: str
    region: str
    total_results: int
    new_domains: int
    relevant_found: int
    executed_at: str = field(default_factory=lambda: datetime.now().isoformat())

    @property
    def score(self) -> float:
        if self.new_domains == 0:
            return 0.0
        return self.relevant_found / self.new_domains


@dataclass
class Company:
    name: str
    domain: str
    country: Optional[str]
    categories: list[str]
    business_model: str  # manufacturer, retailer, marketplace, oem, odm
    products: list[str]
    contact: Optional[str]
    relevance_score: int  # 1-10
    reasoning: str
    source_url: str
    found_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class CrawlerState:
    checked_domains: set[str] = field(default_factory=set)
    checked_marketplace_urls: set[str] = field(default_factory=set)
    query_history: list[QueryResult] = field(default_factory=list)
    manufacturers: list[Company] = field(default_factory=list)
    retailers: list[Company] = field(default_factory=list)
    competitors: list[Company] = field(default_factory=list)
    marketplace_leads: list[Company] = field(default_factory=list)
    marketplace_evals: dict[str, MarketplaceEval] = field(default_factory=dict)
    insights: list[str] = field(default_factory=list)
    total_sessions: int = 0
    last_session: Optional[str] = None

    def add_domain(self, domain: str):
        self.checked_domains.add(domain.lower().replace("www.", ""))

    def is_domain_checked(self, domain: str) -> bool:
        return domain.lower().replace("www.", "") in self.checked_domains

    def add_marketplace_url(self, url: str):
        self.checked_marketplace_urls.add(url)

    def is_marketplace_url_checked(self, url: str) -> bool:
        return url in self.checked_marketplace_urls

    def add_query_result(self, result: QueryResult):
        self.query_history.append(result)

    def get_queries_for_region(self, region: str) -> list[str]:
        return [q.query for q in self.query_history if q.region == region]

    def get_query_stats(self, region: str = None) -> list[QueryResult]:
        if region:
            return [q for q in self.query_history if q.region == region]
        return self.query_history

    def get_failed_queries(self, region: str = None) -> list[str]:
        stats = self.get_query_stats(region)
        return [q.query for q in stats if q.score == 0.0]

    def get_successful_patterns(self, region: str = None) -> list[str]:
        stats = self.get_query_stats(region)
        good = [q for q in stats if q.score >= 0.3]
        return [q.query for q in sorted(good, key=lambda x: x.score, reverse=True)[:5]]

    def add_company(self, company: Company, from_marketplace: bool = False):
        if from_marketplace:
            self.marketplace_leads.append(company)
        elif company.business_model == "competitor":
            self.competitors.append(company)
        elif company.business_model in ("manufacturer", "oem", "odm"):
            self.manufacturers.append(company)
        else:
            self.retailers.append(company)

    def update_marketplace_eval(self, domain: str, name: str, region: str,
                                found: int, relevant: int):
        if domain not in self.marketplace_evals:
            self.marketplace_evals[domain] = MarketplaceEval(
                name=name, domain=domain, region=region
            )

        ev = self.marketplace_evals[domain]
        ev.total_listings_found += found
        ev.relevant_manufacturers += relevant
        ev.quality_score = ev.relevant_manufacturers / ev.total_listings_found if ev.total_listings_found > 0 else 0.0
        ev.last_searched = datetime.now().isoformat()

    def add_insight(self, insight: str):
        if insight not in self.insights:
            self.insights.append(insight)

    def get_summary(self, region: str = None, marketplace_mode: bool = False) -> str:
        mfr_relevant = [c for c in self.manufacturers if c.relevance_score >= 6]
        ret_relevant = [c for c in self.retailers if c.relevance_score >= 6]
        mp_relevant = [c for c in self.marketplace_leads if c.relevance_score >= 6]
        region_queries = self.get_query_stats(region) if region else self.query_history
        failed = [q for q in region_queries if q.score == 0.0]
        good = [q for q in region_queries if q.score >= 0.3]

        summary = f"""Bisherige Sessions: {self.total_sessions}
Aktuelle Region: {region or 'alle'}
Modus: {'Marketplace' if marketplace_mode else 'Standard'}
Geprüfte Domains: {len(self.checked_domains)}
Geprüfte Marketplace-URLs: {len(self.checked_marketplace_urls)}
Queries in dieser Region: {len(region_queries)} ({len(good)} gut, {len(failed)} ohne Treffer)
Hersteller: {len(self.manufacturers)} (davon {len(mfr_relevant)} relevant)
Relevante Retailer: {len(self.retailers)} (davon {len(ret_relevant)} relevant)
Konkurrenten: {len(self.competitors)}
Marketplace-Leads: {len(self.marketplace_leads)} (davon {len(mp_relevant)} relevant)
Top-Queries: {', '.join(q.query[:30] for q in sorted(region_queries, key=lambda x: x.score, reverse=True)[:3]) or 'keine'}
Erkenntnisse:
{chr(10).join(f'- {i}' for i in self.insights[-10:])}"""

        if self.marketplace_evals:
            summary += "\n\nMarketplace-Bewertungen:"
            for domain, ev in sorted(self.marketplace_evals.items(), key=lambda x: x[1].quality_score, reverse=True):
                summary += f"\n  {ev.name}: {ev.quality_score:.0%} ({ev.relevant_manufacturers}/{ev.total_listings_found})"

        return summary


class StateManager:
    def __init__(self, state_dir: str = "crawler_state"):
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(exist_ok=True)
        self.state_file = self.state_dir / "state.json"
        self.results_file = self.state_dir / "results.json"
        self.state = self._load()

    def _load(self) -> CrawlerState:
        if not self.state_file.exists():
            return CrawlerState()

        with open(self.state_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        state = CrawlerState(
            checked_domains=set(data.get("checked_domains", [])),
            checked_marketplace_urls=set(data.get("checked_marketplace_urls", [])),
            insights=data.get("insights", []),
            total_sessions=data.get("total_sessions", 0),
            last_session=data.get("last_session")
        )

        for q in data.get("query_history", []):
            state.query_history.append(QueryResult(**q))
        for c in data.get("manufacturers", []):
            state.manufacturers.append(Company(**c))
        for c in data.get("retailers", []):
            state.retailers.append(Company(**c))
        for c in data.get("competitors", []):
            state.competitors.append(Company(**c))
        for c in data.get("marketplace_leads", []):
            state.marketplace_leads.append(Company(**c))
        for domain, ev in data.get("marketplace_evals", {}).items():
            state.marketplace_evals[domain] = MarketplaceEval(**ev)

        return state

    def save(self):
        data = {
            "checked_domains": list(self.state.checked_domains),
            "checked_marketplace_urls": list(self.state.checked_marketplace_urls),
            "query_history": [asdict(q) for q in self.state.query_history],
            "manufacturers": [asdict(c) for c in self.state.manufacturers],
            "retailers": [asdict(c) for c in self.state.retailers],
            "competitors": [asdict(c) for c in self.state.competitors],
            "marketplace_leads": [asdict(c) for c in self.state.marketplace_leads],
            "marketplace_evals": {k: asdict(v) for k, v in self.state.marketplace_evals.items()},
            "insights": self.state.insights,
            "total_sessions": self.state.total_sessions,
            "last_session": self.state.last_session
        }

        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        with open(self.results_file, "w", encoding="utf-8") as f:
            json.dump({
                "manufacturers": [asdict(c) for c in self.state.manufacturers],
                "retailers": [asdict(c) for c in self.state.retailers],
                "competitors": [asdict(c) for c in self.state.competitors],
                "marketplace_leads": [asdict(c) for c in self.state.marketplace_leads],
                "marketplace_evals": {k: asdict(v) for k, v in self.state.marketplace_evals.items()},
            }, f, indent=2, ensure_ascii=False)

        self._export_csv()

    def _export_csv(self):
        company_fields = [
            "name", "domain", "country", "categories", "business_model",
            "products", "contact", "relevance_score", "reasoning", "source_url", "found_at"
        ]

        exports = [
            ("manufacturers", self.state.manufacturers),
            ("retailers", self.state.retailers),
            ("competitors", self.state.competitors),
            ("marketplace_leads", self.state.marketplace_leads),
        ]

        for name, companies in exports:
            if not companies:
                continue
            csv_path = self.state_dir / f"{name}.csv"
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=company_fields)
                writer.writeheader()
                for c in companies:
                    row = asdict(c)
                    row["categories"] = "; ".join(row["categories"])
                    row["products"] = "; ".join(row["products"])
                    writer.writerow(row)

        if self.state.marketplace_evals:
            mp_fields = ["name", "domain", "region", "total_listings_found",
                         "relevant_manufacturers", "quality_score", "last_searched", "notes"]
            csv_path = self.state_dir / "marketplace_ratings.csv"
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=mp_fields)
                writer.writeheader()
                for ev in sorted(self.state.marketplace_evals.values(),
                                 key=lambda x: x.quality_score, reverse=True):
                    writer.writerow(asdict(ev))

        if self.state.query_history:
            query_fields = ["query", "region", "total_results", "new_domains",
                            "relevant_found", "score", "executed_at"]
            csv_path = self.state_dir / "query_history.csv"
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=query_fields)
                writer.writeheader()
                for q in self.state.query_history:
                    row = asdict(q)
                    row["score"] = f"{q.score:.2f}"
                    writer.writerow(row)

    def start_session(self):
        self.state.total_sessions += 1
        self.state.last_session = datetime.now().isoformat()

    def end_session(self):
        self.save()