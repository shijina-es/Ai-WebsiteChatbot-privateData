from bs4 import BeautifulSoup

def extract_text(html):
    if not html:
        return ""
    soup = BeautifulSoup(html, "lxml")

    # Remove scripts, styles, nav, footer etc.
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()

    text = soup.get_text(separator=" ", strip=True)
    return " ".join(text.split())