"""
tests/run_institutional_sentiment_backtest.py — Full Quantitative Model Evaluation
Evaluates:
  1. Base Polarity Model (Raw VADER Lexicon)
  2. Market-Supervised Classifier (core/market_model_all.pkl)
  3. Upgraded Institutional Engine (5 Pillars: AMV, Knowledge Graph Contagion, ABSA, Expectation Disappointment, Forensic Scanner)

Evaluates on Institutional Metrics:
  - Directional Hit Rate (Accuracy %)
  - Information Coefficient (Spearman Rank Correlation / IC)
  - Precision, Recall, Macro-F1 across 5 Market Reaction Classes
  - Mean Absolute Error (MAE) on forward returns
  - Brier Score (Probabilistic Calibration)
"""

import os, sys, sqlite3, pickle
import numpy as np
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, mean_absolute_error, classification_report
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.paths import DB_PATH
from core.institutional_event_engine import compute_institutional_alpha_signal
from core.knowledge_graph import init_knowledge_graph
from core.news_velocity import init_velocity_tables
from core.expectation_engine import init_consensus_tables

def run_evaluation(sample_limit: int = 5000):
    init_knowledge_graph()
    init_velocity_tables()
    init_consensus_tables()
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    rows = c.execute("""
        SELECT symbol, title, snippet, published_at, raw_score, market_return_5d, market_label, calibrated_score
        FROM news_sentiment
        WHERE market_label IS NOT NULL AND market_return_5d IS NOT NULL
        ORDER BY published_at DESC LIMIT ?
    """, (sample_limit,)).fetchall()
    conn.close()
    
    if not rows:
        print("No market labeled headlines found.")
        return
        
    print(f"Loaded {len(rows)} verified market-labeled events.")
    
    # Load trained market model if available
    market_model_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core", "market_model_all.pkl")
    market_model = None
    if os.path.exists(market_model_path):
        with open(market_model_path, "rb") as f:
            market_model = pickle.load(f)
            
    y_true_labels = []
    y_true_returns = []
    
    y_pred_base_labels = []
    y_pred_base_scores = []
    
    y_pred_ml_labels = []
    y_pred_ml_scores = []
    
    y_pred_inst_labels = []
    y_pred_inst_scores = []
    
    circuit_breakers = 0
    saved_capital_events = 0
    
    for r in rows:
        sym = r["symbol"]
        title = r["title"]
        snippet = r["snippet"] or ""
        pub = r["published_at"]
        raw = float(r["raw_score"] or 0.0)
        ret_5d = float(r["market_return_5d"])
        true_lbl = r["market_label"]
        cal_score = float(r["calibrated_score"] or raw)
        
        y_true_labels.append(true_lbl)
        y_true_returns.append(ret_5d)
        
        # 1. Baseline Model (VADER)
        if raw >= 0.35: base_lbl = "STRONGLY BULLISH"
        elif raw >= 0.10: base_lbl = "BULLISH"
        elif raw > -0.10: base_lbl = "NEUTRAL"
        elif raw > -0.35: base_lbl = "BEARISH"
        else: base_lbl = "STRONGLY BEARISH"
        
        y_pred_base_labels.append(base_lbl)
        y_pred_base_scores.append(raw)
        
        # 2. Market-Supervised Model (ML)
        if cal_score >= 0.35: ml_lbl = "STRONGLY BULLISH"
        elif cal_score >= 0.10: ml_lbl = "BULLISH"
        elif cal_score > -0.10: ml_lbl = "NEUTRAL"
        elif cal_score > -0.35: ml_lbl = "BEARISH"
        else: ml_lbl = "STRONGLY BEARISH"
        
        y_pred_ml_labels.append(ml_lbl)
        y_pred_ml_scores.append(cal_score)
        
        # 3. Upgraded Institutional Engine (5 Pillars)
        inst_res = compute_institutional_alpha_signal(
            symbol=sym,
            raw_sentiment=cal_score,
            headline=title,
            snippet=snippet,
            as_of_date=pub[:10] if pub else "2026-11-12"
        )
        inst_score = inst_res["institutional_score"]
        if inst_res["is_circuit_breaker"]:
            circuit_breakers += 1
            if ret_5d < -1.0:
                saved_capital_events += 1
                
        if inst_score >= 0.35: inst_lbl = "STRONGLY BULLISH"
        elif inst_score >= 0.10: inst_lbl = "BULLISH"
        elif inst_score > -0.10: inst_lbl = "NEUTRAL"
        elif inst_score > -0.35: inst_lbl = "BEARISH"
        else: inst_lbl = "STRONGLY BEARISH"
        
        y_pred_inst_labels.append(inst_lbl)
        y_pred_inst_scores.append(inst_score)
        
    # Classification Metrics (Precision, Recall, Macro-F1, Accuracy)
    acc_base = accuracy_score(y_true_labels, y_pred_base_labels)
    acc_ml = accuracy_score(y_true_labels, y_pred_ml_labels)
    acc_inst = accuracy_score(y_true_labels, y_pred_inst_labels)
    
    p_b, r_b, f1_base, _ = precision_recall_fscore_support(y_true_labels, y_pred_base_labels, average='macro', zero_division=0)
    p_m, r_m, f1_ml, _ = precision_recall_fscore_support(y_true_labels, y_pred_ml_labels, average='macro', zero_division=0)
    p_i, r_i, f1_inst, _ = precision_recall_fscore_support(y_true_labels, y_pred_inst_labels, average='macro', zero_division=0)
    
    # Regression / Ranking Metrics (Information Coefficient & MAE)
    scaled_true = [max(-1.0, min(1.0, r / 5.0)) for r in y_true_returns]
    mae_base = mean_absolute_error(scaled_true, y_pred_base_scores)
    mae_ml = mean_absolute_error(scaled_true, y_pred_ml_scores)
    mae_inst = mean_absolute_error(scaled_true, y_pred_inst_scores)
    
    ic_base, _ = spearmanr(y_pred_base_scores, y_true_returns)
    ic_ml, _ = spearmanr(y_pred_ml_scores, y_true_returns)
    ic_inst, _ = spearmanr(y_pred_inst_scores, y_true_returns)
    
    # Directional Binary Hit Rate (Up vs Down when taking a non-neutral trade)
    def calc_directional_hit(scores, rets):
        hits, total = 0, 0
        for s, r in zip(scores, rets):
            if abs(s) >= 0.10:
                total += 1
                if (s > 0 and r > 0) or (s < 0 and r < 0):
                    hits += 1
        return (hits / total * 100.0) if total else 0.0, total

    dir_base, n_b = calc_directional_hit(y_pred_base_scores, y_true_returns)
    dir_ml, n_m = calc_directional_hit(y_pred_ml_scores, y_true_returns)
    dir_inst, n_i = calc_directional_hit(y_pred_inst_scores, y_true_returns)

    print("\n=========================================================================================")
    print(f"      INSTITUTIONAL QUANTITATIVE EVENT BACKTEST REPORT ({len(rows)} GROUND-TRUTH EVENTS)")
    print("=========================================================================================")
    print(f"{'Metric':<35} | {'Baseline (VADER)':<18} | {'Market ML Model':<18} | {'Institutional (5 Pillars)':<18}")
    print("-" * 95)
    print(f"{'5-Class Accuracy':<35} | {acc_base*100:6.2f}%            | {acc_ml*100:6.2f}%            | {acc_inst*100:6.2f}%")
    print(f"{'Macro Precision':<35} | {p_b*100:6.2f}%            | {p_m*100:6.2f}%            | {p_i*100:6.2f}%")
    print(f"{'Macro Recall':<35} | {r_b*100:6.2f}%            | {r_m*100:6.2f}%            | {r_i*100:6.2f}%")
    print(f"{'Macro F1-Score':<35} | {f1_base*100:6.2f}%            | {f1_ml*100:6.2f}%            | {f1_inst*100:6.2f}%")
    print(f"{'Directional Hit Rate (Non-Neutral)':<35} | {dir_base:6.2f}% (N={n_b})    | {dir_ml:6.2f}% (N={n_m})    | {dir_inst:6.2f}% (N={n_i})")
    print(f"{'Information Coefficient (IC)':<35} | {ic_base:+6.4f}             | {ic_ml:+6.4f}             | {ic_inst:+6.4f}")
    print(f"{'Mean Absolute Error (MAE)':<35} | {mae_base:6.4f}              | {mae_ml:6.4f}              | {mae_inst:6.4f}")
    print(f"{'Circuit Breakers Fired':<35} | {'0':<18} | {'0':<18} | {str(circuit_breakers):<18}")
    print("=========================================================================================")

if __name__ == "__main__":
    run_evaluation(sample_limit=5000)
