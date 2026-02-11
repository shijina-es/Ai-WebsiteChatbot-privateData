import json
from pathlib import Path
from pdf_processor import process_pdf_folder

def main():
    # 1. Load website pages
    print("Loading website pages...")

    pages_path = Path("output") / "pages.json"
    if not pages_path.exists():
        print("⚠️ Missing output/pages.json. Generating it by crawling the sitemap...")
        try:
            import main as crawl_main
            crawl_main.run()
        except Exception as e:
            raise RuntimeError(
                "Failed to generate output/pages.json. "
                "Run `python main.py` in the crawler folder and ensure output/Sitemap.xml exists."
            ) from e

    if not pages_path.exists():
        raise FileNotFoundError(
            "output/pages.json was not created. Check output/Sitemap.xml and crawler/main.py logs."
        )

    data = json.load(open(pages_path, "r", encoding="utf-8"))
    
    items = []
    
    # 2. Add website pages
    for d in data:
        items.append({
            "source": d.get("url"),
            "text": d.get("text"),
            "document_type": "website",
            "file_name": None
        })
    
    print(f"✅ {len(items)} website pages loaded")
    
    # 3. Add PDF pages
    print("\nProcessing PDFs...")
    try:
        pdf_data = process_pdf_folder("pdfs")
        items.extend(pdf_data)
        print(f"✅ {len(pdf_data)} PDF chunks loaded")
    except Exception as e:
        print(f"⚠️ PDF error: {e}")
    
    # 4. Save everything
    json.dump(
        items, 
        open("output/input_for_embeddings.json", "w", encoding="utf-8"), 
        ensure_ascii=False, 
        indent=2
    )
    
    print(f"\n✅ Wrote output/input_for_embeddings.json")
    print(f"Total: {len(items)} items")

if __name__ == "__main__":
    main()
