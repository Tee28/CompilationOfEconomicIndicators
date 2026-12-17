"""No-key BTC / crypto sources: Bitstamp daily OHLC, CoinMetrics community, alternative.me Fear & Greed,
DefiLlama stablecoin supply. parse_* are pure (fixture-tested); fetch() goes through econ.http only."""
from __future__ import annotations

import json

import pandas as pd

from ..common import EconError, utcnow
from .base import Budget, get_text

BITSTAMP_URL = "https://www.bitstamp.net/api/v2/ohlc/btcusd/"
CM_URL = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
FNG_URL = "https://api.alternative.me/fng/"
LLAMA_URL = "https://stablecoins.llama.fi/stablecoincharts/all"
CM_METRICS = ("PriceUSD", "CapMVRVCur", "AdrActCnt", "HashRate")
BITSTAMP_FIRST = pd.Timestamp("2011-08-01", tz="UTC")
MAX_PAGES = 12


def _frame(rows) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=["date", "value"])
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None).dt.normalize() if len(df) else df["date"]
    return df.dropna().drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)


def parse_bitstamp(js: dict) -> pd.DataFrame:
    """Daily candles -> [date, value=close]; candle timestamp = UTC day start."""
    try:
        ohlc = js["data"]["ohlc"]
    except (KeyError, TypeError):
        raise EconError("bitstamp: unexpected payload (no data.ohlc)") from None
    return _frame([(pd.to_datetime(int(c["timestamp"]), unit="s"), float(c["close"])) for c in ohlc])


def parse_coinmetrics(js: dict, metric: str) -> pd.DataFrame:
    if "data" not in js:
        raise EconError("coinmetrics: unexpected payload (no data)")
    rows = [(r["time"][:10], float(r[metric])) for r in js["data"] if r.get(metric) not in (None, "")]
    return _frame(rows)


def parse_fng(js: dict) -> pd.DataFrame:
    if (js.get("metadata") or {}).get("error"):
        raise EconError("alternative_me: " + str(js["metadata"]["error"])[:80])
    if "data" not in js:
        raise EconError("alternative_me: unexpected payload (no data)")
    return _frame([(pd.to_datetime(int(r["timestamp"]), unit="s"), float(r["value"])) for r in js["data"]])


def parse_llama(js: list) -> pd.DataFrame:
    """Total stablecoin circulating supply in USD (all pegged-USD-equivalent assets)."""
    if not isinstance(js, list):
        raise EconError("defillama: unexpected payload (not a list)")
    rows = []
    for r in js:
        v = ((r.get("totalCirculatingUSD") or {}).get("peggedUSD"))
        if v is not None:
            rows.append((pd.to_datetime(int(r["date"]), unit="s"), float(v)))
    return _frame(rows)


def _json(url, params, source):
    return json.loads(get_text(url, params, source=source).text)


def fetch_bitstamp(since, budget: Budget) -> pd.DataFrame:
    floor = pd.Timestamp(since, tz="UTC") if since is not None else BITSTAMP_FIRST
    end = int(pd.Timestamp(utcnow()).timestamp())
    parts = []
    for _ in range(MAX_PAGES):
        budget.take(1)
        df = parse_bitstamp(_json(BITSTAMP_URL, {"step": 86400, "limit": 1000, "end": end,
                                                 "exclude_current_candle": "true"}, "bitstamp"))
        if df.empty:
            break
        parts.append(df)
        first = df["date"].min()
        if len(df) < 1000 or first.tz_localize("UTC") <= floor:
            break
        end = int(first.tz_localize("UTC").timestamp()) - 1
    if not parts:
        raise EconError("bitstamp: no candles returned")
    return _frame(pd.concat(parts)[["date", "value"]].itertuples(index=False, name=None))


class CMSession:
    """One multi-metric CoinMetrics call per run, shared by all its series."""

    def __init__(self):
        self.js: dict | None = None
        self.key = None

    def load(self, since, budget: Budget) -> dict:
        if self.js is None or self.key != since:
            data, url, params = [], CM_URL, {
                "assets": "btc", "metrics": ",".join(CM_METRICS), "frequency": "1d", "page_size": 10000,
                "start_time": str(since) if since else "2010-07-01", "paging_from": "start"}
            for _ in range(MAX_PAGES):
                budget.take(1)
                js = _json(url, params, "coinmetrics")
                data += js.get("data", [])
                url, params = js.get("next_page_url"), None
                if not url:
                    break
            self.js, self.key = {"data": data}, since
        return self.js


def fetch(spec, since, budget: Budget, cm: CMSession | None = None) -> pd.DataFrame:
    src = spec.source
    if src == "bitstamp":
        df = fetch_bitstamp(since, budget)
    elif src == "coinmetrics":
        df = parse_coinmetrics((cm or CMSession()).load(since, budget), spec.series)
    elif src == "alternative_me":
        budget.take(1)
        df = parse_fng(_json(FNG_URL, {"limit": 0, "format": "json"}, src))
    elif src == "defillama":
        budget.take(1)
        df = parse_llama(_json(LLAMA_URL, None, src))
    else:
        raise EconError(f"crypto connector: unknown source {src}")
    if since is not None:
        df = df[df["date"] >= pd.Timestamp(since)]
    return df.assign(series_id=spec.series, source=src, fetched_at=pd.Timestamp(utcnow()))
