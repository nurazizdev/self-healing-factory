"""Fast, offline tests for the factory's three load-bearing mechanisms:
the self-heal, the schema tripwire, and the broken-detection threshold."""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pytest
from pipeline import repair as repair_mod, adapters
from pipeline.run import validate
from schemas.listing import Listing, ValidationReport

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_heuristic_repair_recovers_the_mutated_dom(monkeypatch):
    """The committed 'redesigned page' must be healable and yield 5 valid rows."""
    html = (ROOT / "lab" / "templates" / "mutated.html").read_text(encoding="utf-8")
    monkeypatch.setattr(repair_mod.sources, "save", lambda s, r: None)  # no disk writes
    rules = {"source": "lab", "url": "http://test/", "version": 1,
             "selectors": {"row": "table.products tbody tr", "name": "td.product-name",
                           "price": "td.product-price", "stock": "td.product-stock"}}
    ok, detail = repair_mod.heuristic_repair("lab", rules, html)
    assert ok, detail
    rows = adapters.LocalAdapter().extract(
        {"url": "http://test/", "selectors": rules["selectors"]}, html)
    good, rep = validate("lab", rows)
    assert rep.valid_rows >= 5, rep.reason()
    assert not rep.broken


def test_schema_tripwire_rejects_bad_rows():
    with pytest.raises(Exception):
        Listing(source="s", name="n/a", price_usd=10)          # placeholder name
    with pytest.raises(Exception):
        Listing(source="s", name="Widget", price_usd=-3)       # non-positive price
    with pytest.raises(Exception):
        Listing(source="s", name="Widget", price_usd="free")   # no number in price
    assert Listing(source="s", name="Widget", price_usd="$1,033.99").price_usd == 1033.99
    assert Listing(source="s", name="Widget", price_usd="Â£51.77").price_usd == 51.77


def test_broken_threshold_flips_at_half():
    assert ValidationReport(source="s", total_rows=0, valid_rows=0).broken
    assert ValidationReport(source="s", total_rows=10, valid_rows=4).broken
    assert not ValidationReport(source="s", total_rows=10, valid_rows=5).broken
