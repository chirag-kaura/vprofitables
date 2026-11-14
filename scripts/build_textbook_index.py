"""
scripts/build_textbook_index.py
================================
Ingests stock_market_book.pdf (172-page official NSE Technical Analysis module)
into a FAISS vector index (core/vector_stores/pure_index.faiss)
using Section & Header-based chunking with sentence-boundary fallback.
Uses sentence-transformers/all-MiniLM-L6-v2 embeddings.
"""

import os
import re
import pickle
import pypdf
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

PDF_PATH = "stock_market_book.pdf"
OUTPUT_DIR = os.path.join("core", "vector_stores")
FAISS_INDEX_PATH = os.path.join(OUTPUT_DIR, "pure_index.faiss")
METADATA_PATH = os.path.join(OUTPUT_DIR, "metadata.pkl")

HEADER_PATTERN = re.compile(
    r"^(CHAPTER\s+\d+|[1-9]\.[0-9]+(?:\.[0-9]+)*\s+[A-Za-z0-9\s\-/&]+|[A-Z\s]{4,}:)",
    re.MULTILINE
)

def extract_and_chunk_pdf(pdf_path: str):
    reader = pypdf.PdfReader(pdf_path)
    total_pages = len(reader.pages)
    print(f"[Build Index] Reading {total_pages} pages from {pdf_path}...")

    chunks = []
    
    for page_idx in range(total_pages):
        page_num = page_idx + 1
        page_obj = reader.pages[page_idx]
        text = page_obj.extract_text() or ""
        text = text.replace('\x00', ' ').strip()
        
        if not text:
            continue
            
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        
        current_section = f"Page {page_num}"
        current_chunk_lines = []
        
        for line in lines:
            # Check for header/section pattern
            if HEADER_PATTERN.match(line) and len(line) < 80:
                if current_chunk_lines:
                    chunk_text = " ".join(current_chunk_lines).strip()
                    if len(chunk_text) >= 60:
                        chunks.append({
                            "text": chunk_text,
                            "page": page_num,
                            "section": current_section,
                            "citation": f"[Page {page_num}]"
                        })
                    current_chunk_lines = []
                current_section = line
                current_chunk_lines.append(line)
            else:
                current_chunk_lines.append(line)
                
                # Sentence boundary fallback if chunk gets too large (> 600 chars)
                if sum(len(l) for l in current_chunk_lines) > 600 and (line.endswith('.') or line.endswith(':')):
                    chunk_text = " ".join(current_chunk_lines).strip()
                    if len(chunk_text) >= 60:
                        chunks.append({
                            "text": chunk_text,
                            "page": page_num,
                            "section": current_section,
                            "citation": f"[Page {page_num}]"
                        })
                    current_chunk_lines = []
                    
        if current_chunk_lines:
            chunk_text = " ".join(current_chunk_lines).strip()
            if len(chunk_text) >= 60:
                chunks.append({
                    "text": chunk_text,
                    "page": page_num,
                    "section": current_section,
                    "citation": f"[Page {page_num}]"
                })

    print(f"[Build Index] Extracted {len(chunks)} structural chunks.")
    return chunks

def build_index():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    chunks = extract_and_chunk_pdf(PDF_PATH)
    
    print("[Build Index] Loading sentence-transformer 'all-MiniLM-L6-v2'...")
    embedder = SentenceTransformer("all-MiniLM-L6-v2")
    
    texts = [c["text"] for c in chunks]
    print(f"[Build Index] Generating embeddings for {len(texts)} chunks...")
    embeddings = embedder.encode(texts, batch_size=64, show_progress_bar=True, normalize_embeddings=True)
    embeddings = np.array(embeddings, dtype=np.float32)
    
    dimension = embeddings.shape[1]
    print(f"[Build Index] Creating FAISS inner product (cosine) index with dimension {dimension}...")
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)
    
    print(f"[Build Index] Saving FAISS index to {FAISS_INDEX_PATH}...")
    faiss.write_index(index, FAISS_INDEX_PATH)
    
    print(f"[Build Index] Saving metadata to {METADATA_PATH}...")
    with open(METADATA_PATH, "wb") as f:
        pickle.dump(chunks, f)
        
    print(f"[Build Index] Indexing successfully completed. Indexed {index.ntotal} vectors.")

if __name__ == "__main__":
    build_index()
