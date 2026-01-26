import httpx
from bs4 import BeautifulSoup
from dataclasses import dataclass


@dataclass
class PageContent:
    url: str
    title: str
    text: str
    success: bool
    error: str = ""


class PageFetcher:
    def __init__(self, timeout: int = 15):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

    def fetch(self, url: str, max_chars: int = 15000) -> PageContent:
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                resp = client.get(url, headers=self.headers)
                resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "html.parser")

            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()

            title = soup.title.string if soup.title else ""
            text = soup.get_text(separator=" ", strip=True)[:max_chars]

            return PageContent(url=url, title=title, text=text, success=True)

        except Exception as e:
            return PageContent(url=url, title="", text="", success=False, error=str(e))