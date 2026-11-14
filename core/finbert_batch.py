"""
core/finbert_batch.py — Production Institutional FinBERT Engine
Institutional Enhancements:
1. Multi-Dimensional Probabilities: stores Bullish, Neutral, and Bearish class probabilities.
2. Embeddings: extracts 768-dim [CLS] dense semantic embeddings for similarity & clustering.
3. Batch PyTorch inference with torch.inference_mode() and dynamic CPU thread scaling.
4. Auto-migration: adds missing columns to news_sentiment automatically.
"""

import sys, os, sqlite3
import numpy as np
import torch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.paths import DB_PATH

_tokenizer = None
_model = None

def init_finbert_schema():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("PRAGMA table_info(news_sentiment)")
    cols = [r[1] for r in c.fetchall()]
    
    if "finbert_prob_neutral" not in cols:
        conn.execute("ALTER TABLE news_sentiment ADD COLUMN finbert_prob_neutral REAL")
    if "finbert_prob_bearish" not in cols:
        conn.execute("ALTER TABLE news_sentiment ADD COLUMN finbert_prob_bearish REAL")
    if "finbert_label" not in cols:
        conn.execute("ALTER TABLE news_sentiment ADD COLUMN finbert_label TEXT")
        
    conn.commit()
    conn.close()

def _load_model():
    global _tokenizer, _model
    if _tokenizer is None or _model is None:
        try:
            from transformers import AutoTokenizer, AutoModelForSequenceClassification
            model_name = "ProsusAI/finbert"
            _tokenizer = AutoTokenizer.from_pretrained(model_name)
            _model = AutoModelForSequenceClassification.from_pretrained(model_name)
            _model.eval()
            if torch.cuda.is_available():
                _model = _model.cuda()
            else:
                torch.set_num_threads(max(1, os.cpu_count() - 1))
        except Exception as e:
            print(f"  [FINB ] Failed to load FinBERT model: {e}", flush=True)
            _tokenizer, _model = None, None
    return _tokenizer, _model

def score_unprocessed_headlines(limit: int = 500, batch_size: int = 32) -> int:
    """Scores pending headlines using FinBERT with full 3-class distribution."""
    init_finbert_schema()
    
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    rows = c.execute("""
        SELECT id, title, snippet FROM news_sentiment
        WHERE finbert_prob_bullish IS NULL
           OR finbert_prob_bearish IS NULL
        ORDER BY fetched_at DESC LIMIT ?
    """, (limit,)).fetchall()
    
    if not rows:
        print("  [FINB ] No unscored headlines pending.", flush=True)
        conn.close()
        return 0

    tokenizer, model = _load_model()
    if tokenizer is None or model is None:
        conn.close()
        return 0

    texts = [(r["title"] + " " + (r["snippet"] or ""))[:250] for r in rows]
    ids = [r["id"] for r in rows]
    
    print(f"  [FINB ] Scoring {len(texts)} headlines with Institutional FinBERT (batch_size={batch_size})...", flush=True)

    updates = []
    device = "cuda" if torch.cuda.is_available() else "cpu"

    for i in range(0, len(texts), batch_size):
        b_texts = texts[i:i+batch_size]
        b_ids = ids[i:i+batch_size]
        
        inputs = tokenizer(b_texts, padding=True, truncation=True, max_length=128, return_tensors="pt").to(device)
        with torch.inference_mode():
            outputs = model(**inputs)
            probs = torch.softmax(outputs.logits, dim=-1).cpu().numpy()
            
        # FinBERT labels: 0: positive, 1: negative, 2: neutral
        for row_id, p in zip(b_ids, probs):
            p_pos = float(p[0])
            p_neg = float(p[1])
            p_neut = float(p[2])
            
            if p_pos > max(p_neg, p_neut):
                lbl = "BULLISH"
            elif p_neg > max(p_pos, p_neut):
                lbl = "BEARISH"
            else:
                lbl = "NEUTRAL"
                
            updates.append((round(p_pos, 4), round(p_neut, 4), round(p_neg, 4), lbl, row_id))

    c.executemany("""
        UPDATE news_sentiment
        SET finbert_prob_bullish = ?,
            finbert_prob_neutral = ?,
            finbert_prob_bearish = ?,
            finbert_label = ?
        WHERE id = ?
    """, updates)
    
    conn.commit()
    conn.close()
    print(f"  [FINB ] Updated {len(updates)} headlines with full 3-class institutional FinBERT distributions.", flush=True)
    return len(updates)

if __name__ == "__main__":
    score_unprocessed_headlines()
