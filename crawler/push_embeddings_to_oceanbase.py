import json
import pymysql
import requests
import os
import hashlib
import numpy as np
from typing import Optional, List
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# -----------------------------------------------
# ENV VARIABLES
# -----------------------------------------------
DB_HOST = os.getenv("DB_HOST")
DB_PORT = int(os.getenv("DB_PORT", 2881))
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")

OLLAMA_EMBED_URL = os.getenv("OLLAMA_EMBED_URL")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL")
OLLAMA_EMBED_MAX_CHARS = int(os.getenv("OLLAMA_EMBED_MAX_CHARS", "6000"))

# Validate required env vars
required_vars = {
    "DB_HOST": DB_HOST,
    "DB_USER": DB_USER,
    "DB_NAME": DB_NAME,
    "OLLAMA_EMBED_URL": OLLAMA_EMBED_URL,
    "OLLAMA_EMBED_MODEL": OLLAMA_EMBED_MODEL,
}
missing = [k for k, v in required_vars.items() if not v]
if missing:
    raise RuntimeError(f"Missing required env variables: {', '.join(missing)}")


# -----------------------------------------------
# DATABASE CONNECTION
# -----------------------------------------------
def connect_db():
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            charset="utf8mb4",
            autocommit=True,
        )
        print("Connected to OceanBase!")
        return conn
    except Exception as e:
        print("Database connection failed:", e)
        exit()


# -----------------------------------------------
# CREATE TABLE IF NOT EXISTS
# -----------------------------------------------
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS website_embeddings (
    id BIGINT(20) NOT NULL AUTO_INCREMENT,
    source_id CHAR(64) NULL,
    url TEXT NULL,
    content LONGTEXT NULL,
    content_hash CHAR(64) NULL,
    embedding JSON NULL,
    document_type VARCHAR(50) DEFAULT 'website',
    file_name TEXT NULL,
    uploaded_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_source_id (source_id)
);
"""


def _ensure_schema(conn) -> None:
    cursor = conn.cursor()
    cursor.execute(CREATE_TABLE_SQL)

    # For existing installations: best-effort migration.
    # OceanBase/MySQL compatibility varies for IF NOT EXISTS.
    for stmt in [
        "ALTER TABLE website_embeddings ADD COLUMN source_id CHAR(64) NULL",
        "ALTER TABLE website_embeddings ADD COLUMN content_hash CHAR(64) NULL",
        "ALTER TABLE website_embeddings ADD UNIQUE KEY uk_source_id (source_id)",
    ]:
        try:
            cursor.execute(stmt)
        except Exception:
            pass


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _source_id(document_type: str, url: Optional[str], file_name: Optional[str]) -> str:
    # Requirement: same URL / same PDF file should appear only once.
    identifier = None
    if document_type == "pdf":
        identifier = file_name or url
    else:
        identifier = url

    if not identifier:
        # Fallback: this should be rare; keeps pipeline from crashing.
        identifier = file_name or "unknown"

    return _sha256_hex(f"{document_type}|{identifier}")


# -----------------------------------------------
# GENERATE EMBEDDING USING OLLAMA API
# -----------------------------------------------
def generate_embedding(text: str, *, log_dims: bool = True) -> Optional[List[float]]:
    try:
        response = requests.post(
            OLLAMA_EMBED_URL,
            json={
                "model": OLLAMA_EMBED_MODEL,
                "prompt": text
            },
            timeout=30
        )
        data = response.json()

        if "embedding" not in data:
            print(f"Error in response: {data}")
            return None

        embedding = data["embedding"]
        if log_dims:
            print(f"Generated embedding with {len(embedding)} dimensions")
        return embedding

    except Exception as e:
        print("Embedding error:", e)
        return None


def _chunk_text_by_chars(text: str, max_chars: int) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []

    if len(text) <= max_chars:
        return [text]

    words = text.split()
    chunks: List[str] = []
    current_words: List[str] = []
    current_len = 0

    for word in words:
        # +1 for the space
        add_len = len(word) + (1 if current_words else 0)
        if current_words and (current_len + add_len) > max_chars:
            chunks.append(" ".join(current_words))
            current_words = [word]
            current_len = len(word)
        else:
            current_words.append(word)
            current_len += add_len

    if current_words:
        chunks.append(" ".join(current_words))

    return chunks


def generate_embedding_for_text(text: str) -> Optional[List[float]]:
    """Generate an embedding for arbitrarily long text.

    If the text is too long for the model context, we chunk it and average
    the chunk embeddings so we can still store one row per URL/PDF.
    """

    chunks = _chunk_text_by_chars(text, OLLAMA_EMBED_MAX_CHARS)
    if not chunks:
        return None

    if len(chunks) == 1:
        return generate_embedding(chunks[0])

    embeddings: List[List[float]] = []
    for idx, chunk in enumerate(chunks, 1):
        emb = generate_embedding(chunk, log_dims=False)
        if emb is None:
            continue
        embeddings.append(emb)

    if not embeddings:
        return None

    arr = np.array(embeddings, dtype=float)
    mean_emb = arr.mean(axis=0)
    print(f"Generated embedding by averaging {len(embeddings)}/{len(chunks)} chunks ({mean_emb.shape[0]} dims)")
    return mean_emb.tolist()


# -----------------------------------------------
# PUSH EMBEDDINGS TO OCEANBASE
# -----------------------------------------------
def push_embeddings(json_path: str, conn):
    cursor = conn.cursor()
    _ensure_schema(conn)

    with open(json_path, "r", encoding="utf-8") as file:
        pages = json.load(file)

    print(f"Total pages: {len(pages)}")

    def _doc_type(page: dict) -> str:
        return page.get("document_type") or page.get("type") or "website"

    # Count types (supports older input schema that used key: "type")
    website_count = sum(1 for p in pages if _doc_type(p) == "website")
    pdf_count = sum(1 for p in pages if _doc_type(p) == "pdf")
    print(f"  - Website: {website_count}")
    print(f"  - PDF: {pdf_count}\n")

    for i, page in enumerate(pages, 1):
        source_type = _doc_type(page)
        url = page.get("source") or page.get("url")
        content = page.get("text")
        file_name = page.get("file_name")

        # Back-compat: older pipeline put the pdf filename in "source"
        if source_type == "pdf" and not file_name and isinstance(page.get("source"), str):
            file_name = page.get("source")

        if not content:
            print("Skipping: missing content")
            continue

        sid = _source_id(source_type, url, file_name)
        new_content_hash = _sha256_hex(content)

        # If rerunning and nothing changed, skip embedding + DB write.
        try:
            cursor.execute(
                "SELECT content_hash FROM website_embeddings WHERE source_id=%s LIMIT 1",
                (sid,),
            )
            row = cursor.fetchone()
            if row and row[0] == new_content_hash:
                print(f"[{i}/{len(pages)}] Skipping unchanged ({source_type})")
                continue
        except Exception:
            # If schema/query not available for some reason, proceed with insert.
            pass

        print(f"[{i}/{len(pages)}] Processing ({source_type})")

        embedding = generate_embedding_for_text(content)
        if embedding is None:
            print("Failed to generate embedding")
            continue

        INSERT_SQL = """
        INSERT INTO website_embeddings
        (source_id, url, content, content_hash, embedding, document_type, file_name, uploaded_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
        ON DUPLICATE KEY UPDATE
            url=VALUES(url),
            content=VALUES(content),
            content_hash=VALUES(content_hash),
            embedding=VALUES(embedding),
            document_type=VALUES(document_type),
            file_name=VALUES(file_name),
            uploaded_at=CURRENT_TIMESTAMP
        """

        cursor.execute(
            INSERT_SQL,
            (
                sid,
                url,
                content,
                new_content_hash,
                json.dumps(embedding),
                source_type,
                file_name
            )
        )

        print("✅ Inserted\n")

    print("\n🎉 All embeddings pushed successfully!")


# -----------------------------------------------
# MAIN
# -----------------------------------------------
if __name__ == "__main__":
    conn = connect_db()
    push_embeddings("output/input_for_embeddings.json", conn)
