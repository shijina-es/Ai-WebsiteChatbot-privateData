import json
import numpy as np
from backend.db import get_connection

def cosine_similarity(v1, v2):
    dot_product = np.dot(v1, v2)
    norm_v1 = np.linalg.norm(v1)
    norm_v2 = np.linalg.norm(v2)
    if norm_v1 == 0 or norm_v2 == 0:
        return 0.0
    return dot_product / (norm_v1 * norm_v2)

def retrieve_top_k(query_embedding, top_k=5):
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            # Fetch embeddings without content to reduce transfer size.
            cursor.execute(
                "SELECT id, url, embedding, document_type, file_name FROM website_embeddings"
            )
            rows = cursor.fetchall()
            
        scored = []
        query_vec = np.array(query_embedding)
        
        for row in rows:
            emb_json = row['embedding']
            if not emb_json:
                continue
                
            if isinstance(emb_json, str):
                try:
                    emb = json.loads(emb_json)
                except:
                    continue
            else:
                emb = emb_json
                
            if not emb:
                continue
                
            emb_vec = np.array(emb)
            score = cosine_similarity(query_vec, emb_vec)
            
            scored.append({
                "row": row,
                "score": float(score),
                "document_type": row.get('document_type', 'website')
            })
            
        # Sort by score descending
        scored.sort(key=lambda x: x['score'], reverse=True)

        top = scored[:top_k]
        if not top:
            return top

        # Fetch content only for the selected top-k ids
        top_ids = [t["row"]["id"] for t in top if t.get("row") and t["row"].get("id") is not None]
        if top_ids:
            with conn.cursor() as cursor:
                placeholders = ",".join(["%s"] * len(top_ids))
                cursor.execute(
                    f"SELECT id, content FROM website_embeddings WHERE id IN ({placeholders})",
                    top_ids,
                )
                id_to_content = {r["id"]: r.get("content") for r in cursor.fetchall()}

            for t in top:
                row = t.get("row") or {}
                row_id = row.get("id")
                if row_id in id_to_content:
                    row["content"] = id_to_content[row_id]
                    t["row"] = row

        return top
        
    finally:
        conn.close()
