import os
import requests
import xml.etree.ElementTree as ET
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def parse_sitemap(sitemap_url):
    # If the provided value is a local file path, read it directly
    if os.path.exists(sitemap_url):
        try:
            with open(sitemap_url, "r", encoding="utf-8") as f:
                data = f.read()
            root = ET.fromstring(data)
        except Exception as e:
            print(f"[ERROR] Failed to read/parse local sitemap {sitemap_url} → {e}")
            return []

        namespace = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
        return [loc.text for loc in root.findall('.//ns:loc', namespace)]

    # Create a session with retry strategy to handle transient connection drops
    session = requests.Session()
    retries = Retry(
        total=5,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    headers = {"User-Agent": "Mozilla/5.0 (compatible; SitemapCrawler/1.0)"}

    try:
        response = session.get(sitemap_url, timeout=30, headers=headers)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] Failed to fetch sitemap {sitemap_url} → {e}")
        return []

    try:
        root = ET.fromstring(response.text)
    except ET.ParseError as e:
        print(f"[ERROR] Failed to parse sitemap XML → {e}")
        return []

    namespace = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    urls = [loc.text for loc in root.findall('.//ns:loc', namespace)]
    return urls