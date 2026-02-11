from flask import Flask, request, jsonify
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

ST_EMBED_MODEL = os.getenv("ST_EMBED_MODEL")

if not ST_EMBED_MODEL:
    raise RuntimeError("ST_EMBED_MODEL is not set in .env")

print(f"Loading embedding model: {ST_EMBED_MODEL}")

# IMPORTANT FIX
model = SentenceTransformer(
    ST_EMBED_MODEL,
    trust_remote_code=True
)

app = Flask(__name__)

@app.route("/embed", methods=["POST"])
def embed_text():
    data = request.json

    if not data or "text" not in data:
        return jsonify({"error": "Missing 'text' field"}), 400

    try:
        embedding = model.encode(data["text"]).tolist()
        return jsonify({"embedding": embedding})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("Embed server running at http://127.0.0.1:5001")
    app.run(host="127.0.0.1", port=5001)
