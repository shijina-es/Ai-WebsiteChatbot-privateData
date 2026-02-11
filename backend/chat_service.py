import random
import re
from backend.ollama_client import get_embedding, get_completion
from backend.rag import retrieve_top_k

try:
    from langdetect import detect_langs  # type: ignore
except Exception:
    detect_langs = None

# Constants
GREETINGS = [
    'hi', 'hello', 'hey', 'hii', 'hiii', 'helo',
    'good morning', 'good afternoon', 'good evening',
    'namaste', 'namaskar', 'hai', 'sup', 'yo',
    'greetings', 'howdy', 'hola'
]

GREETING_RESPONSES = [
    "Hello! 👋 Welcome! I'm here to help you learn about our services and answer any questions.",
    "Hi there! 😊 Thanks for visiting. What would you like to know about what we offer?",
    "Hey! Great to see you here! Feel free to ask me anything about our website and services.",
    "Hello! I'm your website assistant. How can I help you explore our features today?",
    "Hi! 👋 Welcome to our website. I'm here to guide you through our services!"
]

CASUAL_QUESTIONS = [
    {"patterns": ['how are you', 'how r u', 'how do you do', 'whats up', "what's up", 'sup'],
     "response": "I'm doing great, thank you! 😊 I'm here and ready to help you explore our services. What can I assist you with today?"},
    {"patterns": ['who are you', 'what are you', 'your name'],
     "response": "I'm your website assistant! I'm here to help you learn about our services, features, and answer any questions you have. What would you like to know?"},
    {"patterns": ['what can you do', 'what do you know', 'help me', 'can you help'],
     "response": "I can help you with information about our services, features, pricing, how things work here, and much more! What specific area would you like to know about?"},
    {"patterns": ['thank you', 'thanks', 'thankyou', 'thank u', 'thx'],
     "response": "You're very welcome! 😊 I'm happy to help. Feel free to ask if you need anything else!"},
    {"patterns": ['bye', 'goodbye', 'see you', 'good bye'],
     "response": "Goodbye! 👋 Have a wonderful day! Don't hesitate to come back if you need any help." },
    {"patterns": ['ok', 'okay', 'cool', 'alright', 'nice'],
     "response": "Great! 😊 Is there anything else I can help you with today?" }
]

def is_greeting(message):
    msg = message.lower().strip()
    return any(msg == g or msg.startswith(g + ' ') for g in GREETINGS)

def get_casual_response(message):
    msg = message.lower().strip()
    for item in CASUAL_QUESTIONS:
        if any(pattern in msg for pattern in item["patterns"]):
            return item["response"]
    return None


def _is_english(message: str) -> bool:
    msg = (message or "").strip()
    if not msg:
        return True

    # Prefer a real language detector when available.
    if detect_langs is not None:
        try:
            langs = detect_langs(msg)
            if not langs:
                return True
            best = langs[0]
            # best.lang like 'en', 'es', etc. best.prob is a float.
            if getattr(best, "lang", None) == "en" and getattr(best, "prob", 0.0) >= 0.70:
                return True
            return False
        except Exception:
            # Fall back to heuristic below.
            pass

    # Heuristic fallback: if there are lots of non-Latin characters, treat as non-English.
    # This won't catch every case (e.g., Spanish without accents), but avoids false-blocking English.
    letters = re.findall(r"[A-Za-z]", msg)
    non_latin = re.findall(r"[^\x00-\x7F]", msg)
    if non_latin and len(non_latin) >= 2:
        return False
    if len(msg) >= 20 and len(letters) / max(1, len(msg)) < 0.40:
        return False
    return True

def make_receptionist_tone(answer):
    cleaned = answer.strip()
    
    # Transform third-person to first-person plural
    replacements = [
        (r'\b(The website|This website|The platform|This platform)\s+(offers|provides|has|includes|allows|enables|supports|features)', r'We \2'),
        (r'\b(The website|This website|The platform|This platform)\s+(is|can be|will be)', r'We \2'),
        (r'\b(Users|Customers|Visitors|People)\s+can\b', r'You can'),
        (r'\b(Users|Customers|Visitors|People)\s+(are able to|may|will be able to)', r'You \2'),
        (r'\bThe service\b', r'Our service'),
        (r'\bThe site\b', r'We'),
        (r'\bThe company\b', r'We'),
        (r'\bThis service\b', r'Our service'),
        (r'\bThese services\b', r'Our services'),
        (r'\bThe feature\b', r'Our feature'),
        (r'\bThe tool\b', r'Our tool')
    ]
    
    for pattern, repl in replacements:
        cleaned = re.sub(pattern, repl, cleaned, flags=re.IGNORECASE)

    # Remove meta-commentary
    removals = [
        r'^(This|It|The content|The website|The platform)\s+(appears to be|seems to be|looks like|may be|could be|might be|is likely|suggests)\s+',
        r'^According to (the\s+)?(content|information|text|document|website|material)[,:\s]+',
        r'^Based on (the\s+)?(information|content|text|document)[,:\s]+',
        r'^The provided (text|content|information|document|material)\s+',
        r'^(It\s+)?(appears that|seems that|looks like)\s+',
        r'^This is an?\s+'
    ]
    for pattern in removals:
        cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)
        
    cleaned = re.sub(r'^This is a\s+(website|platform|service|tool|feature)\s+(that|which)\s+', 'We ', cleaned, flags=re.IGNORECASE)

    # Remove uncertain language mid-sentence
    cleaned = re.sub(r'\s+(appears to|seems to|may|might|could|possibly|likely)\s+', ' ', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s+apparently\s+', ' ', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s+presumably\s+', ' ', cleaned, flags=re.IGNORECASE)

    if cleaned:
        cleaned = cleaned[0].upper() + cleaned[1:]
        
    if cleaned and not cleaned[-1] in '.!?':
        cleaned += '.'
        
    return cleaned

def format_source(row, score):
    source = {
        "score": f"{score:.4f}",
        "document_type": row.get("document_type")
    }
    
    if row.get("document_type") == 'pdf':
        source["type"] = "📄 PDF Document"
        source["name"] = row.get("file_name") or "Document"
        source["url"] = row.get("url")
    else:
        source["type"] = "🌐 Website"
        source["url"] = row.get("url")
        try:
            from urllib.parse import urlparse
            source["domain"] = urlparse(row.get("url")).hostname
        except:
            source["domain"] = row.get("url")
            
    return source

def process_chat(message):
    if not message:
        return {"error": "Message required"}

    # 1. Greetings
    if is_greeting(message):
        return {
            "answer": random.choice(GREETING_RESPONSES),
            "sources": [],
            "type": "greeting"
        }

    # 2. Casual
    casual_resp = get_casual_response(message)
    if casual_resp:
        return {
            "answer": casual_resp,
            "sources": [],
            "type": "casual"
        }
        
    if len(message.strip()) < 3:
        return {
            "answer": "I didn't quite catch that. Could you please tell me more about what you'd like to know? 😊",
            "sources": [],
            "type": "unclear"
        }

    # 2.5 Language gate (before embeddings/RAG)
    if not _is_english(message):
        return {
            "answer": "I can help best in English—could you rephrase your question in English?",
            "sources": [],
            "type": "non_english"
        }

    # 3. RAG
    print(f"Generating embedding for: {message}")
    query_vector = get_embedding(message)
    
    top_results = retrieve_top_k(query_vector, top_k=5)
    
    if not top_results or top_results[0]["score"] < 0.4:
        return {
            "answer": "I don't have specific information about that right now, but I'm here to help! 😊 Could you try asking about our main services, features, or how to get started? Or feel free to rephrase your question.",
            "sources": [],
            "type": "low_confidence"
        }

    max_score = top_results[0]["score"]
    avg_score = sum(t["score"] for t in top_results) / len(top_results)
    print(f"Max score: {max_score:.4f}, Avg score: {avg_score:.4f}")
    
    # Specific link check
    # (Simplified regex for speed)
    asking_for_link = re.search(r'\b(link to|page for|url for|find the page|about page|contact page|location of)\b', message, re.IGNORECASE) or \
                      re.search(r'\b(give me|show me|where is|where can i find) .*(link|page|url)\b', message, re.IGNORECASE)
                      
    if asking_for_link and max_score < 0.6:
         return {
            "answer": "I don't have information about that specific page in my knowledge base. Could you browse our website menu to find what you're looking for, or ask me about our services and features? 😊",
            "sources": [],
            "type": "no_specific_page"
        }

    if max_score < 0.45 or avg_score < 0.35:
        return {
            "answer": "I don't have specific information about that right now, but I'm here to help! 😊 Could you try asking about our main services, features, or how to get started? Or feel free to rephrase your question.",
            "sources": [],
            "type": "low_confidence"
        }

    context = ""
    for t in top_results:
        row = t["row"]
        type_label = "PDF DOCUMENT" if row.get("document_type") == 'pdf' else "WEBSITE"
        source_name = row.get("file_name") if row.get("document_type") == 'pdf' else row.get("url")
        content_snippet = row.get("content", "")[:1000]
        context += f"[{type_label}] {source_name}\nCONTENT: {content_snippet}\n---\n"
        
    prompt = f"""You are a helpful assistant for this website, speaking directly to visitors as if you work here. Answer naturally and confidently about the services and features.

SPEAK LIKE A FRIENDLY RECEPTIONIST:
- Use first-person plural: "We offer...", "Our service provides...", "You can access..."
- Be warm, helpful, and conversational
- Sound knowledgeable and confident
- Keep answers clear and concise (2-4 sentences)
- Answer the question DIRECTLY - don't suggest pages or provide links

STRICT RULES - NEVER DO:
- DON'T say "If you're looking for..."
- DON'T list PDF files or webpage URLs
- DON'T reference sources or citations
- DON'T say "Let me know if you have questions"
- NEVER use: "appears to be", "seems to be"

INFORMATION AVAILABLE:
{context}

VISITOR QUESTION: {message}

YOUR DIRECT ANSWER (no links, no suggestions, no closing remarks - just facts):"""

    print("Generating completion...")
    raw_answer = get_completion(prompt)
    
    # Post-processing
    # Remove link suggestions etc (simplified regex)
    answer = re.sub(r'If you\'?re looking for.*$', '', raw_answer, flags=re.MULTILINE|re.IGNORECASE)
    answer = re.sub(r'I can suggest.*$', '', answer, flags=re.MULTILINE|re.IGNORECASE)
    
    # Receptionist tone
    answer = make_receptionist_tone(answer)
    
    # Safety Check
    if len(answer) < 15:
        answer = "I'm here to help you learn about our services and features! What specific topic would you like to know more about?"

    return {
        "answer": answer,
        "sources": [format_source(t["row"], t["score"]) for t in top_results],
        "type": "knowledge"
    }
