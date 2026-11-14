import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unittest
import pandas as pd
from core.validation.pandera_schemas import validate_daily_prices, DailyPricesSchema
from core.validation.pydantic_models import (
    ToolGetHistoricalTrendInput,
    ToolGetTradeSetupInput,
    ToolGetCompanyNewsInput
)
from core.tools.tool_registry import tool_get_historical_trend, tool_get_trade_setup

class TestValidationSuite(unittest.TestCase):

    def test_pandera_daily_prices(self):
        # 1. Valid dataframe
        valid_data = pd.DataFrame([
            {"symbol": "RELIANCE", "trade_date": "2026-11-06", "open": 2500.0, "high": 2550.0, "low": 2480.0, "close": 2520.0, "volume": 100000},
            {"symbol": "RELIANCE", "trade_date": "2026-11-05", "open": 2490.0, "high": 2510.0, "low": 2470.0, "close": 2500.0, "volume": 120000},
        ])
        val_df, dropped = validate_daily_prices(valid_data)
        self.assertEqual(dropped, 0)
        self.assertEqual(len(val_df), 2)

        # 2. Weekend data and negative price (should be dropped)
        corrupted_data = pd.DataFrame([
            {"symbol": "TCS", "trade_date": "2026-11-08", "open": 3200.0, "high": 3250.0, "low": 3180.0, "close": 3210.0, "volume": 50000}, # Sunday
            {"symbol": "TCS", "trade_date": "2026-11-06", "open": 3200.0, "high": 3250.0, "low": 3180.0, "close": -10.0, "volume": 50000},   # Negative close
            {"symbol": "TCS", "trade_date": "2026-11-06", "open": 3200.0, "high": 3250.0, "low": 3180.0, "close": 3210.0, "volume": 50000},   # Valid
        ])
        val_df2, dropped2 = validate_daily_prices(corrupted_data, drop_invalid=True)
        self.assertEqual(len(val_df2), 1)
        self.assertEqual(dropped2, 2)

    def test_pydantic_tool_contracts(self):
        # 1. Valid trend input
        inp = ToolGetHistoricalTrendInput(symbol="tata motors.ns", lookback="5d")
        self.assertEqual(inp.symbol, "TATA MOTORS")
        self.assertEqual(inp.lookback, "5d")

        # 2. Invalid lookback format raises ValueError
        with self.assertRaises(ValueError):
            ToolGetHistoricalTrendInput(symbol="TCS", lookback="invalid_lookback")

        # 3. Trade setup validation
        t_inp = ToolGetTradeSetupInput(symbol="reliance", top_n=5)
        self.assertEqual(t_inp.symbol, "RELIANCE")
        self.assertEqual(t_inp.top_n, 5)

        # 4. Out of bounds top_n raises ValueError
        with self.assertRaises(ValueError):
            ToolGetTradeSetupInput(symbol="INFY", top_n=999)

    def test_tool_registry_execution(self):
        # Tool call with valid inputs
        res = tool_get_historical_trend(symbol="RELIANCE", lookback="3d")
        self.assertIn("status", res)
        self.assertEqual(res["status"], "success")

        # Tool call with invalid inputs handled gracefully without throwing unhandled exceptions
        res_err = tool_get_historical_trend(symbol="RELIANCE", lookback="illegal_period_xyz")
        self.assertEqual(res_err["status"], "error")
        self.assertIn("Validation Error", res_err["message"])

if __name__ == "__main__":
    unittest.main()
