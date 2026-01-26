import os
from dataclasses import dataclass
from urllib.parse import urlparse
from serpapi import GoogleSearch

REGION_CONFIG = {
    "DACH": {"gl": "de", "hl": "de"},
    "EU": {"gl": "eu", "hl": "en"},
    "NA": {"gl": "us", "hl": "en"},
    "ASIA": {"gl": "cn", "hl": "en"},
}

B2B_MARKETPLACES = {
    "alibaba.com": {"name": "Alibaba", "region": "ASIA", "type": "b2b"},
    "made-in-china.com": {"name": "Made-in-China", "region": "ASIA", "type": "b2b"},
    "globalsources.com": {"name": "Global Sources", "region": "ASIA", "type": "b2b"},
    "dhgate.com": {"name": "DHgate", "region": "ASIA", "type": "b2b"},
    "taiwantrade.com": {"name": "TaiwanTrade", "region": "ASIA", "type": "b2b"},
    "tradewheel.com": {"name": "TradeWheel", "region": "ASIA", "type": "b2b"},
    "indiamart.com": {"name": "IndiaMart", "region": "ASIA", "type": "b2b"},
    "europages.com": {"name": "Europages", "region": "EU", "type": "b2b"},
    "wlw.de": {"name": "Wer liefert was (DE)", "region": "DACH", "type": "b2b"},
    "wlw.at": {"name": "Wer liefert was (AT)", "region": "DACH", "type": "b2b"},
    "wlw.ch": {"name": "Wer liefert was (CH)", "region": "DACH", "type": "b2b"},
    "kompass.com": {"name": "Kompass", "region": "EU", "type": "b2b"},
    "thomasnet.com": {"name": "ThomasNet", "region": "NA", "type": "b2b"},
}

CONSUMER_MARKETPLACES = {
    "amazon.com", "amazon.de", "amazon.co.uk", "amazon.fr", "amazon.it", "amazon.es",
    "ebay.com", "ebay.de", "ebay.co.uk",
    "aliexpress.com",
    "wish.com",
}

ALWAYS_BLOCKED = {
    "reddit.com",
    "wikipedia.org", "de.wikipedia.org", "en.wikipedia.org",
    "youtube.com",
    "facebook.com",
    "instagram.com",
    "twitter.com", "x.com",
    "linkedin.com",
    "pinterest.com",
    "tiktok.com",
    "quora.com",
}


@dataclass
class SearchResult:
    title: str
    url: str
    domain: str
    snippet: str
    is_marketplace: bool = False
    marketplace_name: str = ""


class SerpClient:
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("SERPAPI_KEY")
        if not self.api_key:
            raise ValueError("SERPAPI_KEY nicht gesetzt")

    def search(self, query: str, region: str = "DACH", num_results: int = 10,
               marketplace_mode: bool = False) -> list[SearchResult]:
        config = REGION_CONFIG.get(region, REGION_CONFIG["DACH"])

        params = {
            "q": query,
            "api_key": self.api_key,
            "num": num_results,
            "engine": "google",
            "gl": config["gl"],
            "hl": config["hl"],
        }

        search = GoogleSearch(params)
        results = search.get_dict()

        parsed = []
        for r in results.get("organic_results", []):
            url = r.get("link", "")
            domain = urlparse(url).netloc.lower().replace("www.", "")

            if any(blocked in domain for blocked in ALWAYS_BLOCKED):
                continue

            if any(blocked in domain for blocked in CONSUMER_MARKETPLACES):
                continue

            is_b2b_marketplace = any(mp in domain for mp in B2B_MARKETPLACES.keys())
            marketplace_name = ""
            if is_b2b_marketplace:
                for mp_domain, mp_info in B2B_MARKETPLACES.items():
                    if mp_domain in domain:
                        marketplace_name = mp_info["name"]
                        break

            if marketplace_mode:
                if not is_b2b_marketplace:
                    continue
            else:
                if is_b2b_marketplace:
                    continue

            parsed.append(SearchResult(
                title=r.get("title", ""),
                url=url,
                domain=domain,
                snippet=r.get("snippet", ""),
                is_marketplace=is_b2b_marketplace,
                marketplace_name=marketplace_name
            ))

        return parsed

    def get_marketplace_list(self, region: str = None) -> list[dict]:
        result = []
        for domain, info in B2B_MARKETPLACES.items():
            if region is None or info["region"] == region:
                result.append({"domain": domain, **info})
        return result