"""The data contract. Everything in the factory validates against this.

If a scraped row does not fit here, the scraper is considered BROKEN.
This is the tripwire that makes self-healing observable.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class Listing(BaseModel):
    """One product / competitor offering scraped from a source page."""

    source: str = Field(..., min_length=1, description="source id, e.g. 'lab' or 'competitor_a'")
    name: str = Field(..., min_length=2, max_length=300)
    price_usd: float = Field(..., gt=0, lt=1_000_000)
    in_stock: bool = True
    url: Optional[str] = None
    scraped_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v or v.lower() in {"n/a", "null", "none", "-"}:
            raise ValueError("empty or placeholder name")
        return v

    @field_validator("price_usd", mode="before")
    @classmethod
    def _coerce_price(cls, v):
        if isinstance(v, str):
            import re
            m = re.search(r"\d[\d,]*\.?\d*", v)
            if not m:
                raise ValueError(f"no number in price {v!r}")
            return float(m.group().replace(",", ""))
        return v


class ValidationReport(BaseModel):
    source: str
    total_rows: int
    valid_rows: int
    errors: list[str] = []

    @property
    def broken(self) -> bool:
        """A source is broken if we got nothing usable, or lost most rows."""
        if self.total_rows == 0:
            return True
        return self.valid_rows < max(1, int(self.total_rows * 0.5))

    def reason(self) -> str:
        if self.total_rows == 0:
            return "extractor returned 0 rows (selectors no longer match the page)"
        return f"only {self.valid_rows}/{self.total_rows} rows passed schema validation"
