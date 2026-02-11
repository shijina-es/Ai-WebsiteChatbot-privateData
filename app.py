from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import subprocess
import sys
from pathlib import Path
from backend.chat_service import process_chat
from werkzeug.utils import secure_filename

# Import crawler tools (path adjustment might be needed depending on how python handles imports from sibling dirs)
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), 'crawler'))

try:
    from crawler.pdf_processor import extract_text_from_pdf
except ImportError:
    # Fallback or simple implementation if import fails
    import PyPDF2
    def extract_text_from_pdf(path):
        text = ""
        with open(path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text += page.extract_text() + "\n"
        return text

app = Flask(__name__, static_folder='static')
CORS(app)

# Load env
from dotenv import load_dotenv
load_dotenv()
PORT = int(os.getenv("PORT", 3000))

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    if os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/api/chat', methods=['POST'])
def chat_endpoint():
    data = request.json
    message = data.get("message", "")
    response = process_chat(message)
    return jsonify(response)

@app.route('/api/upload-pdf', methods=['POST'])
def upload_pdf():
    if 'pdf' not in request.files:
        return jsonify({"error": "No file part"}), 400
        
    file = request.files['pdf']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    if file:
        filename = secure_filename(file.filename)
        if not filename.lower().endswith(".pdf"):
            return jsonify({"error": "Only .pdf files are supported"}), 400

        repo_root = Path(__file__).resolve().parent
        pdf_dir = repo_root / "crawler" / "pdfs"
        pdf_dir.mkdir(parents=True, exist_ok=True)

        filepath = pdf_dir / filename
        file.save(filepath)

        print(f"Saved PDF to: {filepath}")
        print("Triggering crawler pipeline...")

        python_exe = repo_root / "venv" / "bin" / "python"
        if not python_exe.exists():
            python_exe = Path(os.environ.get("VIRTUAL_ENV", "")) / "bin" / "python"
        if not python_exe.exists():
            python_exe = Path(sys.executable) if sys.executable else Path("python3")

        try:
            # crawler/main.py internally chdirs into the crawler folder.
            # Stream logs to this server's console while still capturing a tail for API errors.
            proc = subprocess.Popen(
                [str(python_exe), "crawler/main.py"],
                cwd=str(repo_root),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )

            output_tail = ""
            assert proc.stdout is not None
            for line in proc.stdout:
                print(line, end="")
                output_tail = (output_tail + line)[-4000:]

            returncode = proc.wait()
            if returncode != 0:
                print("crawler/main.py failed")
                return jsonify({
                    "error": "Crawler pipeline failed",
                    "details": output_tail[-2000:] if output_tail else "No output captured",
                }), 500

            return jsonify({
                "message": "File uploaded; crawler pipeline executed",
                "filename": filename,
            })
        except Exception as e:
            print(f"Error running crawler pipeline: {e}")
            return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print(f"Server running on http://localhost:{PORT}")
    app.run(host='0.0.0.0', port=PORT, debug=True)
