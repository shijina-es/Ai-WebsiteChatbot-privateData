from flask import Flask, request, jsonify
import pymysql, json, numpy as np
import requests, os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)

# DB connect
def connect_db():
    return pymysql.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        charset="utf8mb4",
        autocommit=True
    )

# Generate embedding using Ollama
def embed(text):
    r = requests.post(
        os.getenv("OLLAMA_EMBED_URL"),
        json={
            "model": os.getenv("OLLAMA_EMBED_MODEL"),
            "input": text
        }
    )
    return r.json()["embedding"]

# Cosine Similarity
def cosine(a, b):
    a = np.array(a)
    b = np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

@app.post("/search")
def search():
    data = request.json
    query = data.get("query")

    if not query:
        return {"error": "Query is required"}, 400

    query_embedding = embed(query)

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id, content, embedding FROM website_embeddings")
    rows = cursor.fetchall()

    scored = []
    for (id, content, emb_json) in rows:
        emb = json.loads(emb_json)
        score = cosine(query_embedding, emb)
        scored.append((score, content))

    scored.sort(reverse=True)
    top3 = scored[:3]

    return jsonify({
        "results": [
            {"score": s, "content": c}
            for s, c in top3
        ]
    })

if __name__ == "__main__":
    app.run(port=5001)
