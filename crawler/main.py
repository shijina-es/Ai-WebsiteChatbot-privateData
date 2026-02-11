import json
import os
from pathlib import Path

from tqdm import tqdm


SCRIPT_DIR = Path(__file__).resolve().parent
SITEMAP_URL = os.path.join("output", "Sitemap.xml")  # replace with your target sitemap


def _chdir_to_script_dir() -> None:
    os.chdir(SCRIPT_DIR)


def _import_crawler_modules():
    """Import crawler helpers regardless of invocation location.

    This repo has scripts under [crawler/] and the actual package under [crawler/crawler/].
    Depending on where you invoke Python from, imports resolve differently.
    """

    try:
        from crawler.sitemap_parser import parse_sitemap  # type: ignore
        from crawler.page_fetcher import fetch_page  # type: ignore
        from crawler.text_extractor import extract_text  # type: ignore
    except ModuleNotFoundError:
        from crawler.crawler.sitemap_parser import parse_sitemap  # type: ignore
        from crawler.crawler.page_fetcher import fetch_page  # type: ignore
        from crawler.crawler.text_extractor import extract_text  # type: ignore

    return parse_sitemap, fetch_page, extract_text


def run():
    """Crawl sitemap URLs and write output/pages.json.

    Note: This function is intentionally crawl-only because prepare_input.py
    imports this module and calls run() when pages.json is missing.
    """

    _chdir_to_script_dir()
    parse_sitemap, fetch_page, extract_text = _import_crawler_modules()

    print("\n🚀 Parsing Sitemap...")
    urls = parse_sitemap(SITEMAP_URL)
    print(f"Found {len(urls)} URLs")

    results = []

    for url in tqdm(urls, desc="Crawling pages"):
        html = fetch_page(url)
        text = extract_text(html)
        results.append({
            "url": url,
            "text": text,
        })

    with open("output/pages.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print("\n🎉 Done. Extracted text saved to: output/pages.json")


def pipeline() -> None:
    """Run the full crawler pipeline.

    Order:
      1) prepare_input.py (writes output/input_for_embeddings.json)
      2) push_embeddings_to_oceanbase.py (pushes embeddings to OceanBase)
    """

    _chdir_to_script_dir()

    print("\n▶ Step 1/2: prepare_input")
    import prepare_input

    prepare_input.main()

    print("\n▶ Step 2/2: push_embeddings_to_oceanbase")
    import push_embeddings_to_oceanbase as push

    conn = push.connect_db()
    try:
        push.push_embeddings("output/input_for_embeddings.json", conn)
    finally:
        try:
            conn.close()
        except Exception:
            pass


if __name__ == "__main__":
    pipeline()
