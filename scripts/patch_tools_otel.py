with open('core/tools/tool_registry.py', 'r', encoding='utf-8') as f:
    code = f.read()

header_target = "from core.validation.pydantic_models import ("
header_replacement = """from core.telemetry import trace_span
from core.validation.pydantic_models import ("""

if header_target in code and "from core.telemetry import trace_span" not in code:
    code = code.replace(header_target, header_replacement, 1)

# Instrument tool 1
code = code.replace('def tool_get_live_price(symbol: str) -> Dict[str, Any]:', '@trace_span("tool_get_live_price", {"tool.category": "atomic_price"})\ndef tool_get_live_price(symbol: str) -> Dict[str, Any]:')

# Instrument tool 2
code = code.replace('def tool_get_historical_trend(symbol: str, lookback: str = "5d") -> Dict[str, Any]:', '@trace_span("tool_get_historical_trend", {"tool.category": "trend_analysis"})\ndef tool_get_historical_trend(symbol: str, lookback: str = "5d") -> Dict[str, Any]:')

# Instrument tool 3
code = code.replace('def tool_get_company_news(symbol: str, days: int = 3, limit: int = 5) -> Dict[str, Any]:', '@trace_span("tool_get_company_news", {"tool.category": "news_sentiment"})\ndef tool_get_company_news(symbol: str, days: int = 3, limit: int = 5) -> Dict[str, Any]:')

# Instrument tool 5
code = code.replace('def tool_get_trade_setup(symbol: Optional[str] = None, investment_type: str = "SWING", top_n: int = 1) -> Dict[str, Any]:', '@trace_span("tool_get_trade_setup", {"tool.category": "trade_advisory"})\ndef tool_get_trade_setup(symbol: Optional[str] = None, investment_type: str = "SWING", top_n: int = 1) -> Dict[str, Any]:')

with open('core/tools/tool_registry.py', 'w', encoding='utf-8') as f:
    f.write(code)

print("SUCCESSFULLY_INSTRUMENTED_TOOL_REGISTRY")
