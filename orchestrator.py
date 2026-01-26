import time
from state import StateManager, Company, QueryResult
from serp_client import SerpClient
from fetcher import PageFetcher
from claude_clients import ClaudeAnalyst, ClaudeCritic

INITIAL_QUERIES = {
    "DACH": [
        "Babyphone Hersteller OEM",
        "Babykamera Produzent Fertigung",
        "baby monitor manufacturer Germany",
        "Babyphone Produktion Deutschland",
        "Babyfon Entwicklung Hardware",
        "infant monitor OEM Germany",
        "Babyüberwachung Hersteller Produktion",
        "baby camera producer Germany Austria",
        "Babyphone Eigenfertigung Unternehmen",
        "video baby monitor manufacturer Europe",
    ],
    "EU": [
        "baby monitor manufacturer OEM Europe",
        "baby camera hardware producer EU",
        "infant monitor factory Europe",
        "baby monitor OEM ODM Europe",
        "baby surveillance camera manufacturer",
        "baby monitor production company EU",
        "video baby monitor producer Europe",
        "smart baby monitor OEM manufacturer",
    ],
    "NA": [
        "baby monitor manufacturer OEM USA",
        "baby camera hardware producer America",
        "infant monitor factory United States",
        "baby monitor OEM company USA",
        "baby surveillance camera manufacturer US",
        "video baby monitor producer USA Canada",
        "smart baby monitor hardware manufacturer",
        "baby monitor R&D company America",
    ],
    "ASIA": [
        "baby monitor OEM factory China",
        "baby camera manufacturer Shenzhen",
        "infant monitor ODM producer China",
        "baby monitor factory supplier Guangdong",
        "baby camera OEM manufacturer Taiwan",
        "wifi baby monitor factory China",
        "baby monitor hardware producer Asia",
        "smart baby camera ODM Shenzhen",
        "baby monitor manufacturing company China",
    ],
}

MARKETPLACE_QUERIES = {
    "DACH": [
        "site:wlw.de Babyphone Hersteller",
        "site:wlw.de Babykamera Produzent",
        "site:europages.com baby monitor manufacturer Germany",
    ],
    "EU": [
        "site:europages.com baby monitor manufacturer",
        "site:kompass.com baby camera producer",
    ],
    "NA": [
        "site:thomasnet.com baby monitor manufacturer",
    ],
    "ASIA": [
        "site:alibaba.com baby monitor OEM factory",
        "site:alibaba.com baby camera manufacturer",
        "site:made-in-china.com baby monitor factory",
        "site:made-in-china.com baby camera OEM",
        "site:globalsources.com baby monitor manufacturer",
        "site:taiwantrade.com baby monitor OEM",
    ],
}


class Orchestrator:
    def __init__(self, region: str = "DACH", marketplace_mode: bool = False):
        self.region = region.upper()
        self.marketplace_mode = marketplace_mode

        if self.region not in INITIAL_QUERIES:
            raise ValueError(f"Unbekannte Region: {region}. Verfügbar: {list(INITIAL_QUERIES.keys())}")

        self.state_mgr = StateManager()
        self.serp = SerpClient()
        self.fetcher = PageFetcher()
        self.analyst = ClaudeAnalyst()
        self.critic = ClaudeCritic()
        self.queries_this_session = 0
        self.max_queries = 50
        self.current_marketplace = None

    def run(self):
        self.state_mgr.start_session()
        state = self.state_mgr.state

        mode_str = "MARKETPLACE" if self.marketplace_mode else "STANDARD"
        print(f"\n=== Session {state.total_sessions} gestartet ({self.region} - {mode_str}) ===")
        print(state.get_summary(self.region, self.marketplace_mode))
        print()

        query_queue = self._build_initial_queue()

        while query_queue and self.queries_this_session < self.max_queries:
            query = query_queue.pop(0)

            if not self._process_query(query):
                continue

            if self.queries_this_session % 5 == 0 and self.queries_this_session > 0:
                new_queries = self._get_next_queries(query)
                for q in new_queries:
                    if q not in query_queue and q not in state.get_queries_for_region(self.region):
                        query_queue.append(q)

            time.sleep(1)

        self.state_mgr.end_session()
        print(f"\n=== Session beendet ===")
        print(state.get_summary(self.region, self.marketplace_mode))

    def _build_initial_queue(self) -> list[str]:
        state = self.state_mgr.state
        executed = state.get_queries_for_region(self.region)
        queue = []

        source = MARKETPLACE_QUERIES if self.marketplace_mode else INITIAL_QUERIES
        for q in source.get(self.region, []):
            if q not in executed:
                queue.append(q)

        return queue[:self.max_queries]

    def _process_query(self, query: str) -> bool:
        state = self.state_mgr.state
        executed = state.get_queries_for_region(self.region)
        failed = state.get_failed_queries(self.region)
        successful = state.get_successful_patterns(self.region)

        decision = self.critic.validate_query(query, executed, state.insights, failed, successful)

        if not decision.approved:
            print(f"[KRITIKER] Query abgelehnt: '{query}' - {decision.reason}")
            if decision.improved_query:
                print(f"[KRITIKER] Verbesserte Query: '{decision.improved_query}'")
                query = decision.improved_query
            else:
                return False

        print(f"\n[QUERY {self.queries_this_session + 1}/{self.max_queries}] {query}")

        results = self.serp.search(query, region=self.region, marketplace_mode=self.marketplace_mode)
        self.queries_this_session += 1

        if self.marketplace_mode:
            new_results = [r for r in results if not state.is_marketplace_url_checked(r.url)]
            print(f"  → {len(results)} Ergebnisse, {len(new_results)} neue URLs")

            if results and results[0].marketplace_name:
                self.current_marketplace = {
                    "name": results[0].marketplace_name,
                    "domain": results[0].domain
                }
        else:
            new_results = [r for r in results if not state.is_domain_checked(r.domain)]
            print(f"  → {len(results)} Ergebnisse, {len(new_results)} neue Domains")

        relevant_count = 0
        seen_this_query = set()

        for result in new_results:
            key = result.url if self.marketplace_mode else result.domain
            if key in seen_this_query:
                continue
            seen_this_query.add(key)

            if self.marketplace_mode:
                state.add_marketplace_url(result.url)
            else:
                state.add_domain(result.domain)

            if self._process_result(result):
                relevant_count += 1

        query_result = QueryResult(
            query=query,
            region=self.region,
            total_results=len(results),
            new_domains=len(new_results),
            relevant_found=relevant_count
        )
        state.add_query_result(query_result)

        if self.marketplace_mode and self.current_marketplace:
            state.update_marketplace_eval(
                domain=self.current_marketplace["domain"],
                name=self.current_marketplace["name"],
                region=self.region,
                found=len(new_results),
                relevant=relevant_count
            )

        score_pct = f"{query_result.score:.0%}" if new_results else "n/a"
        print(f"  → Query-Score: {score_pct} ({relevant_count}/{len(new_results)} relevant)")

        self.state_mgr.save()
        return True

    def _process_result(self, result) -> bool:
        label = result.url if self.marketplace_mode else result.domain
        print(f"  → Prüfe: {label[:60]}")

        page = self.fetcher.fetch(result.url)
        if not page.success:
            print(f"    ✗ Fetch fehlgeschlagen: {page.error[:50]}")
            return False

        try:
            analysis = self.analyst.analyze_page(
                result.url, page.title, page.text, self.region,
                is_marketplace_listing=self.marketplace_mode
            )
        except Exception as e:
            print(f"    ✗ Analyse fehlgeschlagen: {e}")
            return False

        if not analysis.is_relevant:
            print(f"    ○ Nicht relevant: {analysis.business_model} - {analysis.reasoning[:60]}")
            return False

        if analysis.business_model in ("marketplace", "distributor", "software", "other"):
            print(f"    ○ Übersprungen: {analysis.business_model}")
            return False

        valid, concern, adjusted_score = self.critic.validate_analysis(analysis, result.url)
        if not valid:
            print(f"    ⚠ Kritiker-Einwand: {concern}")
            if adjusted_score is not None:
                analysis.relevance_score = adjusted_score
                print(f"    ⚠ Score angepasst: {adjusted_score}")

        company = Company(
            name=analysis.name,
            domain=result.domain,
            country=analysis.country,
            categories=analysis.categories,
            business_model=analysis.business_model,
            products=analysis.products,
            contact=analysis.contact,
            relevance_score=analysis.relevance_score,
            reasoning=analysis.reasoning + (f" [Kritiker: {concern}]" if concern else ""),
            source_url=result.url
        )

        self.state_mgr.state.add_company(company, from_marketplace=self.marketplace_mode)

        if analysis.business_model == "competitor":
            print(f"    ⚡ Konkurrent: {analysis.name} (Score: {analysis.relevance_score})")
        else:
            cat = "Hersteller" if analysis.business_model in ("manufacturer", "oem", "odm") else "Retailer"
            src = f" [via {result.marketplace_name}]" if self.marketplace_mode else ""
            print(f"    ✓ {cat}: {analysis.name} ({analysis.business_model}, Score: {analysis.relevance_score}){src}")

        return True

    def _get_next_queries(self, last_query: str) -> list[str]:
        state = self.state_mgr.state

        recent = state.manufacturers[-5:] + state.retailers[-5:]
        summary = f"{len(recent)} neue Unternehmen, davon {sum(1 for c in recent if c.relevance_score >= 6)} relevant"

        result = self.analyst.suggest_next_queries(
            state.get_summary(self.region),
            last_query,
            summary,
            self.region
        )

        if result.insight:
            state.add_insight(result.insight)
            print(f"[ERKENNTNIS] {result.insight}")

        if not result.should_continue:
            print(f"[ANALYST] Empfiehlt Stopp: {result.reasoning}")
            return []

        return result.next_queries