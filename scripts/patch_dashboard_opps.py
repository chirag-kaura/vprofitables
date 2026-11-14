import os

APP_PATH = "app.py"
with open(APP_PATH, "r", encoding="utf-8") as f:
    content = f.read()

target = '''                    quote = price_cache.get(sym, {})
                    cmp = float(quote.get("close") or 0)
                    crossed = (direction == "long" and cmp > 0 and (cmp <= stop or cmp >= target)) or (direction == "short" and cmp > 0 and (cmp >= stop or cmp <= target))
                    if crossed:
                        continue
                    sector_weight = (sectors.get(sector, 0.0) / total_value * 100) if total_value > 0 else 0.0'''

replacement = '''                    quote = price_cache.get(sym, {})
                    cmp = float(quote.get("close") or 0)
                    crossed = (direction == "long" and cmp > 0 and (cmp <= stop or cmp >= target)) or (direction == "short" and cmp > 0 and (cmp >= stop or cmp <= target))
                    if crossed:
                        continue

                    # ── 4-Stage Gated Architecture Confirmation Check ──
                    try:
                        from core.pillar_engine import score_pillars
                        p_score = score_pillars(sym, conn=conn)
                        if p_score.get("is_killed"):
                            continue  # Prune noise & invalidated setups from opportunities
                        p_detail = p_score.get("pillar_scores", {})
                        p_comp = p_score.get("composite_score", 0.0)
                        p_conf_reasons = p_score.get("reasons_confirm", [])
                    except Exception:
                        p_detail = {"structure": 1, "derivatives": 0, "smart_money": 0, "macro_sentiment": 1}
                        p_comp = 2.0
                        p_conf_reasons = []

                    sector_weight = (sectors.get(sector, 0.0) / total_value * 100) if total_value > 0 else 0.0'''

target_item = '''                        "current_price": cmp or None, "sector": sector,
                        "sector_weight_pct": round(sector_weight, 2),
                        "fit_reason": fit_reason
                    })'''

replacement_item = '''                        "current_price": cmp or None, "sector": sector,
                        "sector_weight_pct": round(sector_weight, 2),
                        "fit_reason": fit_reason,
                        "pillar_scores": p_detail,
                        "composite_score": p_comp,
                        "confirm_reasons": p_conf_reasons
                    })'''

if target in content and target_item in content:
    content = content.replace(target, replacement, 1)
    content = content.replace(target_item, replacement_item, 1)
    with open(APP_PATH, "w", encoding="utf-8") as f:
        f.write(content)
    print("Successfully patched dashboard_opportunities with 4-pillar gating in app.py")
else:
    print("Target blocks not found in app.py")
