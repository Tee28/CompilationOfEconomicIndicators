"""Offline tests for the no-key crypto connectors (fixtures only; http.get monkeypatched)."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from econ import http, registry
from econ.common import CONFIG, EconError, load_yaml
from econ.connectors import crypto
from econ.connectors.base import Budget, BudgetExhausted

FX = Path(__file__).parent / "fixtures"


def jf(name):
    return json.loads((FX / name).read_text(encoding="utf-8"))


class Resp:
    def __init__(self, obj):
        self.text, self.status_code = json.dumps(obj), 200
        self.content = self.text.encode()


def spec(source, series):
    return SimpleNamespace(source=source, series=series)


def test_parse_bitstamp():
    df = crypto.parse_bitstamp(jf("bitstamp_ohlc.json"))
    assert list(df["date"].dt.strftime("%Y-%m-%d")) == ["2011-08-18", "2011-08-19", "2011-08-20"]
    assert df["value"].tolist() == [10.5, 10.1, 10.9]
    with pytest.raises(EconError):
        crypto.parse_bitstamp({"oops": 1})


def test_parse_coinmetrics_skips_missing_metric():
    js = jf("coinmetrics_btc.json")
    assert len(crypto.parse_coinmetrics(js, "PriceUSD")) == 3
    mv = crypto.parse_coinmetrics(js, "CapMVRVCur")
    assert len(mv) == 2 and mv["date"].min() == pd.Timestamp("2024-01-02")
    assert len(crypto.parse_coinmetrics(js, "HashRate")) == 1


def test_parse_fng_and_error():
    df = crypto.parse_fng(jf("alternative_fng.json"))
    assert df["value"].tolist() == [40.0, 25.0] and df["date"].iloc[0] == pd.Timestamp("2018-02-01")
    with pytest.raises(EconError):
        crypto.parse_fng({"data": [], "metadata": {"error": "bad"}})


def test_parse_llama_skips_empty_usd():
    df = crypto.parse_llama(jf("defillama_stables.json"))
    assert df["value"].tolist() == [1.1e9, 1.2e9]
    assert df["date"].iloc[0] == pd.Timestamp("2017-11-29")


def test_fetch_routes_no_key_and_vintage_columns(monkeypatch):
    seen = []

    def fake_get(url, headers=None, timeout=None):
        seen.append(url)
        assert "key" not in url.lower()
        if "bitstamp" in url:
            return Resp(jf("bitstamp_ohlc.json"))
        if "coinmetrics" in url:
            return Resp(jf("coinmetrics_btc.json"))
        if "alternative.me" in url:
            return Resp(jf("alternative_fng.json"))
        return Resp(jf("defillama_stables.json"))

    monkeypatch.setattr(http, "get", fake_get)
    cm = crypto.CMSession()
    for src, ser, n in [("bitstamp", "BTCUSD", 3), ("coinmetrics", "PriceUSD", 3), ("coinmetrics", "AdrActCnt", 3),
                        ("alternative_me", "FNG", 2), ("defillama", "STABLE_USD", 2)]:
        df = crypto.fetch(spec(src, ser), None, Budget(5, src), cm)
        assert len(df) == n and set(df["series_id"]) == {ser} and set(df["source"]) == {src}
        assert df["fetched_at"].notna().all()
    assert sum("coinmetrics" in u for u in seen) == 1  # shared session: one call for both series
    since = crypto.fetch(spec("alternative_me", "FNG"), pd.Timestamp("2018-02-02").date(), Budget(2), cm)
    assert len(since) == 1


def test_budget_exhausted(monkeypatch):
    monkeypatch.setattr(http, "get", lambda *a, **k: Resp(jf("defillama_stables.json")))
    with pytest.raises(BudgetExhausted):
        crypto.fetch(spec("defillama", "STABLE_USD"), None, Budget(0))


def test_sources_declared_with_required_fields():
    srcs = load_yaml(CONFIG / "sources.yaml")["sources"]
    for sid in ("bitstamp", "coinmetrics", "alternative_me", "defillama"):
        s = srcs[sid]
        assert s["license_class"] in ("open", "attributed", "internal") and "key_env" not in s
        assert s["budget"] and s["cadence"] and s["sla_days"] is not None and s["lag_days"] is not None
        assert s["fallback"] and s["series"] and s["terms_url"] and s["probe"]["url"].startswith("https://")
    assert srcs["alternative_me"]["attribution"]
    assert registry.load() is not None
