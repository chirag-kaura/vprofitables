with open('core/tools/tool_registry.py', 'r', encoding='utf-8') as f:
    code = f.read()

# 1. Add pydantic imports at top if not present
import_block = '''from core.paths import get_db_connection
from core.agents.agent_1_price import NIFTY_50_MAP, resolve_nifty50_symbol
from core.tools.period_parser import parse_flexible_period
from core.gann_math import sq9_levels, time_cycles_from_pivot
from core.validation.pydantic_models import (
    ToolGetHistoricalTrendInput,
    ToolGetTradeSetupInput,
    ToolScanPatternsInput,
    ToolGetCompanyNewsInput,
)'''

code = code.replace(
'''from core.paths import get_db_connection
from core.agents.agent_1_price import NIFTY_50_MAP, resolve_nifty50_symbol
from core.tools.period_parser import parse_flexible_period
from core.gann_math import sq9_levels, time_cycles_from_pivot''',
import_block, 1)

# 2. Add validation wrapper inside tool_get_historical_trend
old_trend = '''def tool_get_historical_trend(symbol: str, lookback: str = "5d") -> Dict[str, Any]:
    """
    Fetch and analyze historical trend for ANY arbitrary lookback period (e.g. 1d, 3d, 7d, 14d, 45d, 90d, 1y).
    Dynamically adjusts row query to exact user specifications with zero arbitrary clamping.
    """'''

new_trend = '''def tool_get_historical_trend(symbol: str, lookback: str = "5d") -> Dict[str, Any]:
    """
    Fetch and analyze historical trend for ANY arbitrary lookback period (e.g. 1d, 3d, 7d, 14d, 45d, 90d, 1y).
    Dynamically adjusts row query to exact user specifications with zero arbitrary clamping.
    """
    # Pydantic contract validation
    try:
        validated = ToolGetHistoricalTrendInput(symbol=symbol, lookback=lookback)
        symbol = validated.symbol
        lookback = validated.lookback
    except Exception as e:
        return {"status": "error", "message": f"Validation Error: {str(e)}"}'''

code = code.replace(old_trend, new_trend, 1)

# 3. Add validation wrapper inside tool_get_company_news
old_news = '''def tool_get_company_news(symbol: str, days: int = 3, limit: int = 5) -> Dict[str, Any]:
    """
    Fetch verified company news headlines and sentiment for the last N days.
    Does NOT return unsolicited charts or patterns.
    """'''

new_news = '''def tool_get_company_news(symbol: str, days: int = 3, limit: int = 5) -> Dict[str, Any]:
    """
    Fetch verified company news headlines and sentiment for the last N days.
    Does NOT return unsolicited charts or patterns.
    """
    try:
        validated = ToolGetCompanyNewsInput(symbol=symbol, days=days)
        symbol = validated.symbol
        days = validated.days
    except Exception as e:
        return {"status": "error", "message": f"Validation Error: {str(e)}"}'''

code = code.replace(old_news, new_news, 1)

# 4. Add validation wrapper inside tool_get_trade_setup
old_trade = '''def tool_get_trade_setup(symbol: Optional[str] = None, investment_type: str = "SWING", top_n: int = 1) -> Dict[str, Any]:
    """
    Executes unified_logic.py decision gates, R:R math, and Kelly sizing.
    If a specific symbol is requested, evaluates that symbol.
    If no symbol or a market-wide request ("best 3 setups", "top swing trades") is made,
    scans the institutional universe for top_n setups passing all gates.
    """'''

new_trade = '''def tool_get_trade_setup(symbol: Optional[str] = None, investment_type: str = "SWING", top_n: int = 1) -> Dict[str, Any]:
    """
    Executes unified_logic.py decision gates, R:R math, and Kelly sizing.
    If a specific symbol is requested, evaluates that symbol.
    If no symbol or a market-wide request ("best 3 setups", "top swing trades") is made,
    scans the institutional universe for top_n setups passing all gates.
    """
    try:
        validated = ToolGetTradeSetupInput(symbol=symbol, investment_type=investment_type, top_n=top_n)
        symbol = validated.symbol
        investment_type = validated.investment_type
        top_n = validated.top_n
    except Exception as e:
        return {"status": "error", "message": f"Validation Error: {str(e)}"}'''

code = code.replace(old_trade, new_trade, 1)

with open('core/tools/tool_registry.py', 'w', encoding='utf-8') as f:
    f.write(code)

print("SUCCESSFULLY_UPDATED_TOOL_REGISTRY")
