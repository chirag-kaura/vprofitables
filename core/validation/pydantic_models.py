"""
core/validation/pydantic_models.py
==================================
Pydantic v2 validation contracts for Chatbot tools and Quantitative API parameters.
Ensures no malformed input (bad lookbacks, invalid symbols, illegal thresholds) enters
the mathematical engines.
"""

from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, Literal
import re

class ToolGetHistoricalTrendInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    symbol: str = Field(..., description="NSE Equity symbol (e.g., RELIANCE, TCS)")
    lookback: str = Field(default="5d", description="Lookback window duration, e.g. '5d', '10d', '2w', '1m', '3m', '1y'")

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, v: str) -> str:
        clean = v.upper().replace(".NS", "").strip()
        # Allow alphanumeric, spaces (for multi-word names like TATA MOTORS), hyphens, underscores, and ampersands
        if not re.match(r"^[A-Z0-9_\-&\s]+$", clean):
            raise ValueError(f"Invalid symbol format: {v}")
        return clean

    @field_validator("lookback")
    @classmethod
    def validate_lookback(cls, v: str) -> str:
        clean = v.lower().strip()
        if not re.match(r"^\d+\s*[dwm]$", clean):
            raise ValueError(f"Lookback must match format like '5d', '10d', '2w', '1m'. Received: {v}")
        return clean


class ToolGetTradeSetupInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    symbol: Optional[str] = Field(default=None, description="Optional symbol (e.g. RELIANCE, TCS). If omitted, scans across all equities.")
    investment_type: Literal["SWING", "SHORT", "LONG"] = Field(default="SWING", description="Investment timeframe horizon")
    top_n: int = Field(default=1, ge=1, le=20, description="Number of trade setups to return (1 to 20)")

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        clean = v.upper().replace(".NS", "").strip()
        if not re.match(r"^[A-Z0-9_\-&\s]+$", clean):
            raise ValueError(f"Invalid symbol format: {v}")
        return clean


class ToolScanPatternsInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    pattern_name: Optional[str] = Field(default=None, description="Optional specific chart pattern name, e.g. 'double top', 'flag', 'head and shoulders'")
    min_rvol: float = Field(default=0.8, ge=0.1, le=50.0, description="Minimum relative volume filter")


class ToolGetCompanyNewsInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    symbol: str = Field(..., description="NSE Equity symbol")
    days: int = Field(default=3, ge=1, le=30, description="Lookback days for news articles (1 to 30)")

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, v: str) -> str:
        clean = v.upper().replace(".NS", "").strip()
        if not re.match(r"^[A-Z0-9_\-&\s]+$", clean):
            raise ValueError(f"Invalid symbol format: {v}")
        return clean


class ChatMessageInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(..., min_length=1, max_length=2000, description="User question or query")
    symbol: Optional[str] = Field(default=None, description="Active context symbol if selected")
    session_id: Optional[str] = Field(default=None, description="Session tracking ID")
