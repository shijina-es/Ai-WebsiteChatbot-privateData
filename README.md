# AI Chatbot (Private Data)

AI Chatbot that uses Retrieval-Augmented Generation (RAG) to answer questions grounded on private data (website pages and uploaded PDFs).

This repository provides a small Flask server, a frontend chat widget, a crawler/data-prep pipeline, and integration with a local Ollama LLM for embeddings and completions.

---

## Features
- Chat endpoint that returns LLM-generated answers grounded in your data
- Upload PDF files (processed and added to the index)
- Crawler to extract website pages and prepare embedding inputs
- Stores embeddings in a MySQL-compatible DB (OceanBase or similar)
- Uses Ollama for embeddings and LLM completions

---

## Quickstart (local)

Prerequisites:
- Python 3.9+ installed
- Local Ollama instance (or compatible API)
- A MySQL-compatible database (OceanBase) for storing embeddings

1. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

2. Create a `.env` file in the project root with the following variables (example):

```
OLLAMA_API_URL=http://localhost:11434
OLLAMA_EMBED_MODEL=nomic-embed-text
OLLAMA_CHAT_MODEL=llama3.2:1b
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=chatboat_db
PORT=3000
```

3. Run the Flask server:

```bash
python app.py
```

Open your browser at `http://localhost:3000` to view the chat widget.

---

## API / Usage

- POST `/api/chat`
	- Body (JSON): `{ "message": "your question" }`
	- Response: JSON with the assistant response.

- POST `/api/upload-pdf`
	- Form file field: `pdf` (multipart/form-data)
	- Uploads the PDF to `crawler/pdfs/` and triggers the pipeline that extracts text and updates the embedding inputs.

Notes:
- The upload endpoint triggers the crawler pipeline by executing `crawler/main.py` from the server process. Check server logs for pipeline output.

---

## Crawler & Data Pipeline

The `crawler/` directory contains helper scripts to:

- Crawl a sitemap and extract website pages (`main.py`, `sitemap_parser.py`, `page_fetcher.py`, `text_extractor.py`)
- Process PDFs and split into chunks (`pdf_processor.py`)
- Prepare `output/input_for_embeddings.json` (`prepare_input.py`)
- Push embeddings into the database (`push_embeddings_to_oceanbase.py`)

To run the pipeline manually:

```bash
cd crawler
python main.py   # or `python -m crawler.main` depending on your environment
```

Or prepare input and push embeddings:

```bash
cd crawler
python prepare_input.py
python push_embeddings_to_oceanbase.py
```

---

## Database

The project stores embeddings and metadata in a table named `website_embeddings`. Ensure your database is reachable using `.env` settings. The DB connector is in `backend/db.py`.

If you need a schema, create a simple table with columns similar to:

```sql
CREATE TABLE website_embeddings (
	id BIGINT PRIMARY KEY AUTO_INCREMENT,
	url TEXT,
	file_name TEXT,
	document_type VARCHAR(64),
	embedding JSON,
	content TEXT
);
```

Adjust the SQL to match your DB engine / performance needs.

---

## Ollama (LLM) Integration

The project calls Ollama's HTTP API for embeddings and completions. Configure `OLLAMA_API_URL`, `OLLAMA_EMBED_MODEL`, and `OLLAMA_CHAT_MODEL` in `.env`.

The client wrapper is `backend/ollama_client.py`.

---

## Development notes

- Backend chat orchestration is in `backend/chat_service.py`.
- Retrieval logic lives in `backend/rag.py` (cosine similarity over stored embeddings).
- PDF extraction and chunking are in `crawler/pdf_processor.py`.
- Adjust chunk size, models, or DB schema as needed for your data volume.

---

## Troubleshooting

- If embeddings or completions fail, confirm `OLLAMA_API_URL` and that the Ollama service is running.
- For DB connection issues, verify `.env` DB settings and connectivity from the host running the server.
- If `crawler/main.py` fails during uploads, run it manually from the `crawler/` folder to see full tracebacks.

---

## Next steps
- Add automated tests for `backend/chat_service.py` and `backend/rag.py`.
- Add a simple script to re-index all content from `output/input_for_embeddings.json`.

---


