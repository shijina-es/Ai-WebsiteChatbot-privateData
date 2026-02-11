import requests
import time

def fetch_page(url):
    try:
        time.sleep(0.5)  # polite crawling
        response = requests.get(url, timeout=30, headers={
            "User-Agent": "Mozilla/5.0 (compatible; SitemapCrawler/1.0)"
        })
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f"[ERROR] Failed to fetch {url} → {e}")
        return None