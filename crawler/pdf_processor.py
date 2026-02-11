import PyPDF2
from pathlib import Path


def extract_text_from_pdf(pdf_path):
    """Compatibility alias used by app.py."""
    return extract_pdf_text(pdf_path)

def extract_pdf_text(pdf_path):
    """Extract text from PDF file"""
    try:
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            text = ""
            
            for page in pdf_reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            
            return text.strip()
    except Exception as e:
        print(f"Error: {e}")
        return ""

def split_into_chunks(text, chunk_size=500):
    """Split text into chunks"""
    words = text.split()
    chunks = []
    current = []
    length = 0
    
    for word in words:
        current.append(word)
        length += len(word) + 1
        
        if length >= chunk_size:
            chunks.append(" ".join(current))
            current = []
            length = 0
    
    if current:
        chunks.append(" ".join(current))
    
    return chunks

def process_pdf_folder(folder_path="pdfs"):
    """Process all PDFs"""
    pdf_data = []
    pdf_folder = Path(folder_path)
    
    if not pdf_folder.exists():
        pdf_folder.mkdir(exist_ok=True)
        print(f"Created '{folder_path}' folder")
        return []
    
    pdf_files = list(pdf_folder.glob("*.pdf"))
    
    if not pdf_files:
        print(f"No PDFs in '{folder_path}'")
        return []
    
    print(f"Found {len(pdf_files)} PDF(s)")
    
    for pdf_file in pdf_files:
        print(f"Processing: {pdf_file.name}")
        text = extract_pdf_text(pdf_file)
        
        if text:
            pdf_data.append({
                "source": None,
                "text": text,
                "document_type": "pdf",
                "file_name": pdf_file.name
            })
            print("  ✅ 1 document created")
    
    return pdf_data
