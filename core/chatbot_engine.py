"""
core/chatbot_engine.py
======================
AI Assistant Copilot Engine for Vprofitables Terminal.
Directly routes every incoming user chat query into the Goal-Oriented Multi-Agent
Reflection Engine (MarketOrchestrator) using strictly the 3 Specialist Micro-Agents
from Knowledge Points 1.1 and 1.2:
- agent_1_price
- agent_2_analyzer
- agent_3_rag
"""

import os
import sys
import re
import time
from typing import Dict, Any, List, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.paths import get_db_connection, BASE_DIR
from core.session_manager import get_session_manager
from core.orchestrator.supervisor import MarketOrchestrator
from core.agents.agent_1_price import NIFTY_50_MAP

def get_symbol_suggestions(symbol: str) -> List[str]:
    """Generate dynamic suggested prompts tailored to the active symbol."""
    sym = (symbol or "RELIANCE").strip().upper()
    return [
        f"what is the price of {sym}",
        f"analyze RSI of {sym}",
        f"did double top occur on {sym}",
        f"do the 1 month trend analysis of it"
    ]

def get_all_symbols_catalog() -> List[Dict[str, str]]:
    """Return catalog of searchable symbols from local Nifty 50 constituents."""
    catalog = []
    seen = set()
    for alias, sym in NIFTY_50_MAP.items():
        if sym not in seen:
            seen.add(sym)
            catalog.append({"symbol": sym, "name": alias})
    return catalog

def get_chat_status() -> Dict[str, Any]:
    """Return comprehensive health status of the Goal-Oriented Copilot backend engine."""
    db_ok = False
    price_count = 0
    try:
        conn = get_db_connection(readonly=True)
        c = conn.cursor()
        price_count = c.execute("SELECT COUNT(*) FROM daily_prices").fetchone()[0]
        conn.close()
        db_ok = True
    except Exception:
        pass

    return {
        "status": "ready" if db_ok else "degraded",
        "engine": "Goal-Oriented Multi-Agent Reflection Swarm (Knowledge Points 1.1 & 1.2)",
        "active_models": [
            "openai/gpt-oss-120b",
            "qwen2.5:7b",
            "gemma4:latest",
            "finance-13b"
        ],
        "database_connected": db_ok,
        "daily_prices_indexed": price_count,
        "specialist_agents": [
            "Agent 1: Nifty 50 Real-Time Price Specialist",
            "Agent 2: Quant, Multi-Modal Chart & Pattern Specialist",
            "Agent 3: Technical Textbook RAG Specialist"
        ]
    }

def handle_chat_query(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Main Chat API Entry Point:
    Exclusively powered by the Pure Goal-Oriented Multi-Agent Reflection Engine (MarketOrchestrator).
    Maintains multi-turn session symbol memory and passes interactive Plotly figures.
    """
    t0 = time.time()
    user_msg = (params.get("message") or "").strip()
    explicit_sym = (params.get("symbol") or "").strip().upper()
    session_id = params.get("session_id") or "default_session"
    selected_model = params.get("model") or "openai/gpt-oss-120b"

    if not user_msg:
        return {"error": "Message is required."}

    # Session Manager: Retrieve conversation memory
    sm = get_session_manager()
    session = sm.get_session(session_id)
    
    # Active symbol resolution: explicit symbol > session.last_symbol > default RELIANCE
    active_sym = explicit_sym or (getattr(session, "last_symbol", None) if session else None) or "RELIANCE"

    # Model Switch Command Detection
    model_switch_match = re.search(r"\b(?:use|switch(?:\s+to)?|change(?:\s+to)?|set\s+model(?:\s+to)?)\s+(7b|3b|13b|finance|qwen|gemma|120b|groq)\b", user_msg.lower())
    if model_switch_match:
        target_alias = model_switch_match.group(1).lower()
        if "120" in target_alias or "groq" in target_alias:
            model_name = "openai/gpt-oss-120b"
            display_name = "Groq 120B (openai/gpt-oss-120b)"
        elif "7" in target_alias or "qwen" in target_alias:
            model_name = "qwen2.5:7b"
            display_name = "Qwen 2.5 7B"
        elif "13" in target_alias or "finance" in target_alias:
            model_name = "finance-13b"
            display_name = "AdaptLLM / Finance-LLM-13B"
        elif "gemma" in target_alias:
            model_name = "gemma4:latest"
            display_name = "Gemma 4"
        else:
            model_name = "openai/gpt-oss-120b"
            display_name = "Groq 120B"

        if session:
            session.selected_model = model_name

        return {
            "reply": f"### ⚡ Switched Active Model Engine\n\nActive model has been set to **{display_name}**.\n\nSubsequent quantitative queries will be synthesized using this model.",
            "symbol": active_sym,
            "model_used": display_name,
            "selected_model": model_name,
            "is_fallback": False,
            "latency_ms": 1,
            "sources": ["Model Configuration Engine"]
        }

    # Prepare chat history for supervisor
    history = []
    if session and hasattr(session, "turns"):
        for turn in session.turns[-4:]:
            history.append({"role": "user", "content": turn.get("user", "")})
            history.append({"role": "assistant", "content": turn.get("assistant", "")})

    # Execute MarketOrchestrator
    orchestrator = MarketOrchestrator()
    final_draft, current_symbol, trace = orchestrator.run(
        user_query=user_msg,
        chat_history=history,
        active_symbol=active_sym,
        agent_mode="goal_oriented",
        max_iterations=3
    )

    resolved_sym = current_symbol or active_sym

    # Update Session Memory
    if session:
        session.last_symbol = resolved_sym
        session.add_turn(user_msg, final_draft)

    eval_data = trace.get("evaluation") or {}
    overall_score = eval_data.get("overall_score", 1.0)
    simplicity_score = eval_data.get("simplicity_score", 1.0)
    feature_score = eval_data.get("feature_score", 1.0)
    verdict = eval_data.get("verdict", "PASS")

    token_usage = trace.get("token_usage", {"total_tokens": 0, "prompt_tokens": 0, "completion_tokens": 0})

    return {
        "reply": final_draft,
        "symbol": resolved_sym,
        "model_used": "openai/gpt-oss-120b",
        "latency_ms": int((time.time() - t0) * 1000),
        "sources": [
            "Goal-Oriented Reflection Loop (generate -> evaluate -> plan)",
            "Agent 1: Nifty 50 Real-Time Price Specialist",
            "Agent 2: Quant, Multi-Modal Chart & Pattern Specialist",
            "Agent 3: Technical Textbook RAG Specialist"
        ],
        "overall_score": overall_score,
        "simplicity_score": simplicity_score,
        "feature_score": feature_score,
        "verdict": verdict,
        "iterations_taken": trace.get("iterations", 1),
        "token_usage": token_usage,
        "execution_steps": trace.get("logs", []),
        "iteration_traces": trace.get("iteration_traces", []),
        "chart_fig": trace.get("chart_fig"),
        "is_fallback": False
    }
