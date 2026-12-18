"""Publish: golden narrative, license gate, schema validation of site JSON, offline e2e `update --dry-run`."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from econ import publish as publish_mod
from econ import registry
from econ.common import Paths
from econ.publish import GateError, build, narrative, scan
from econ.schemas import BaselineSkill, BaseRate, Driver, HorizonForecast, Manifest, MarketPage, Overview, ReturnBand

REPO = Path(__file__).resolve().parents[1]
PH = narrative.phrases()
META = PH["_meta"]


def hf(key="short", p=0.6, conf="Med", band=(-0.05, 0.02, 0.1), drivers=None, n_eff=20) -> HorizonForecast:
    beats = conf != "Low"
    return HorizonForecast(
        key=key, window="1-3m" if key == "short" else "6-12m", p_up=p, return_band=ReturnBand(p10=band[0], p50=band[1], p90=band[2]),
        confidence=conf, skill=BaselineSkill(vs_random_walk=0.1 if beats else -0.1, vs_climatology=0.05, n_eff=n_eff,
                                             beats_baselines=beats),
        drivers=drivers if drivers is not None else [Driver(indicator="growth", label_vi="Tăng trưởng", contribution=0.3, direction="up")],
        narrative_vi="")


# ------------------------------------------------------------------ narrative (golden)
def _texts(node):
    return [t for v in node.values() for t in _texts(v)] if isinstance(node, dict) else [node]


def test_slots_match_meta():
    for tpl, slots in META["templates"].items():
        node = PH
        for part in tpl.split("."):
            node = node[part]
        for t in _texts(node):
            got = set(re.findall(r"\{(\w+)\}", t))
            assert got <= set(slots) | set(META["common_slots"]), (tpl, got)


def test_band_edges():
    cases = {0: "b0_15", 0.149: "b15_30", 0.15: "b15_30", 0.299: "b30_45", 0.45: "b45_55", 0.549: "b55_70",
             0.55: "b55_70", 0.70: "b70_85", 0.85: "b85_100", 1.0: "b85_100", 0.14: "b0_15"}
    for p, b in cases.items():
        assert narrative.band(p) == b, p
    assert set(cases.values()) == set(META["bands"])


@pytest.mark.parametrize("conf", ["High", "Med", "Low"])
@pytest.mark.parametrize("p", [0.05, 0.2, 0.4, 0.5, 0.6, 0.8, 0.95])
def test_short_all_bands_conf(p, conf):
    h = hf("short", p, conf)
    t = narrative.horizon_text("gold", h, "2026-11-24", PH)
    assert PH["prob_phrase"][narrative.band(p)] in t
    assert narrative.pct(p) in t
    assert PH["confidence_vi"][conf] in t
    assert PH["short"]["confidence_note"][conf] in t
    assert not narrative.banned(t, PH)
    assert "{" not in t
    # text never states another band's phrase
    for b, ph in PH["prob_phrase"].items():
        if b != narrative.band(p) and ph not in PH["prob_phrase"][narrative.band(p)]:
            assert ph not in t


def test_golden_short_text():
    t = narrative.horizon_text("gold", hf("short", 0.62, "Med"), "2026-11-24", PH)
    assert t == ("Vàng: nghiêng về tăng (62%) trong 1-3 tháng tới, độ tin cậy Trung bình (tính đến 2026-11-24). "
                 "Mô hình nhỉnh hơn mức so sánh cơ bản, nhưng biên độ còn nhỏ. "
                 "Kiểm định dựa trên 20 mốc độc lập (n_eff). Tăng trưởng đang hỗ trợ xu hướng tăng.")


def test_medium_sign_consistency_and_no_point_p():
    pos = narrative.horizon_text("oil", hf("medium", 0.6, "Low", (-0.1, 0.03, 0.2)), "2026-11-24", PH)
    neg = narrative.horizon_text("oil", hf("medium", 0.4, "Low", (-0.2, -0.03, 0.1)), "2026-11-24", PH)
    assert "+3.0%" in pos and "kết quả thấp hơn dải" in pos and "kết quả cao hơn dải" not in pos  # T022 skew copy
    assert "-3.0%" in neg and "kết quả cao hơn dải" in neg and "kết quả thấp hơn dải" not in neg
    assert "-10.0%" in pos and "+20.0%" in pos
    assert "%)" not in pos.split("lợi suất kỳ vọng")[0]  # no P(up) in the medium headline


def test_driver_direction_from_contribution_sign():
    down = [Driver(indicator="x", label_vi="Lạm phát", contribution=-0.4, direction="down"),
            Driver(indicator="y", label_vi="Tăng trưởng", contribution=0.1, direction="up")]
    t = narrative.horizon_text("gold", hf("short", 0.3, "Low", drivers=down), "2026-11-24", PH)
    assert "Lạm phát đang gây áp lực giảm." in t and "Tăng trưởng đang hỗ trợ" not in t
    none = narrative.horizon_text("gold", hf("short", 0.5, "Low", drivers=[]), "2026-11-24", PH)
    assert PH["driver"]["none"] in none


def test_banned_words_absent_from_all_templates():
    blob = json.dumps({k: v for k, v in PH.items() if k != "_meta"}, ensure_ascii=False)
    assert not narrative.banned(blob, PH)


# ------------------------------------------------------------------ build / gate / schema
@pytest.fixture(scope="module")
def built(synth_store, tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    paths = Paths(data=synth_store.data, ledger=out / "ledger", site=out / "data")
    with pytest.MonkeyPatch.context() as mp:  # contract tests cover every market, incl. ones on publish.hold
        real = publish_mod.cfg
        mp.setattr(publish_mod, "cfg", lambda p, d=None, *a, **k: [] if p == "publish.hold" else real(p, d, *a, **k))
        man = build("2026-11-20", paths)
    return paths, man


def test_publish_hold_keeps_market_off_the_site(synth_store, tmp_path):
    paths = Paths(data=synth_store.data, ledger=tmp_path / "ledger", site=tmp_path / "data")
    man = build("2026-11-20", paths)  # default config: publish.hold = [btc]
    names = {f.name.split(".")[0] for f in man.files}
    assert "btc" not in names and {"overview", "global_macro", "us_equities", "gold", "oil"} <= names
    ov = json.loads(next(p for p in paths.site.glob("overview.*.json")).read_text(encoding="utf-8"))
    assert "btc" not in json.dumps(ov)


def test_published_json_validates_and_hashes(built):
    paths, man = built
    Manifest.model_validate_json((paths.site / "manifest.json").read_text(encoding="utf-8"))
    names = {f.name.split(".")[0] for f in man.files}
    assert names == {"overview", "global_macro", "us_equities", "gold", "oil", "btc"}
    import hashlib

    for f in man.files:
        raw = (paths.site / f.name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == f.hash and f.hash[:8] in f.name and len(raw) == f.bytes
        js = json.loads(raw)
        (Overview if f.name.startswith("overview") else MarketPage).model_validate(js)
        assert len(raw) <= 200 * 1024
        assert not narrative.banned(raw.decode("utf-8"), PH)
    assert scan(paths.site) == []


def test_license_gate_internal_has_no_values(built):
    paths, _ = built
    specs = registry.load()
    us = next(p for p in paths.site.glob("us_equities.*.json"))
    page = json.loads(us.read_text(encoding="utf-8"))
    sp = next(s for s in page["series"] if s["id"] == "sp500")
    assert specs["sp500"].license_class == "internal"
    assert sp["values"] == [] and sp["dates"] == []
    ov = json.loads(next(paths.site.glob("overview.*.json")).read_text(encoding="utf-8"))
    for c in ov["composites"]:
        if c["license"] == "internal":
            assert c["level"] is None
    btc = json.loads(next(paths.site.glob("btc.*.json")).read_text(encoding="utf-8"))  # T014: btc_usd, btc_liquidity
    hidden = {s["id"]: s for s in btc["series"] if s["license"] == "internal"}
    assert {"btc_usd", "btc_liquidity"} <= set(hidden)
    assert all(s["values"] == [] and s["dates"] == [] for s in hidden.values())


def test_scan_catches_tampered_file(built, tmp_path):
    paths, _ = built
    site = tmp_path / "s"
    shutil.copytree(paths.site, site)
    f = next(site.glob("us_equities.*.json"))
    js = json.loads(f.read_text(encoding="utf-8"))
    for s in js["series"]:
        if s["id"] == "sp500":
            s["values"], s["dates"] = [1.0], ["2026-01-01"]
    f.write_text(json.dumps(js), encoding="utf-8")
    assert any("sp500" in p for p in scan(site))
    js["series"][0]["license"] = "open"
    f.write_text(json.dumps(js), encoding="utf-8")
    assert scan(site)


def test_size_budget_fails_build(synth_store, tmp_path, monkeypatch):
    import econ.publish as pub

    monkeypatch.setattr(pub, "cfg", lambda k, d=None: 0)
    with pytest.raises(GateError):
        build("2026-11-20", Paths(data=synth_store.data, site=tmp_path / "d"), write=False)


def test_build_is_deterministic(built, synth_store, tmp_path):
    paths, man = built
    with pytest.MonkeyPatch.context() as mp:  # same (hold-free) config as the `built` fixture
        real = publish_mod.cfg
        mp.setattr(publish_mod, "cfg", lambda p, d=None, *a, **k: [] if p == "publish.hold" else real(p, d, *a, **k))
        again = build("2026-11-20", Paths(data=synth_store.data, site=tmp_path / "d2"))
    assert [f.hash for f in again.files] == [f.hash for f in man.files]


# ------------------------------------------------------------------ e2e (subprocess, offline)
def test_update_dry_run_out_dir(synth_store, tmp_path):
    import os

    env = dict(os.environ, PYTHONUTF8="1", ECON_NO_VENV="1", ECON_DATA_DIR=str(synth_store.data))
    env.pop("FRED_API_KEY", None)
    r = subprocess.run([sys.executable, str(REPO / "econ.py"), "update", "--dry-run", "--asof", "2026-11-20",
                        "--out-dir", str(tmp_path)], capture_output=True, text=True, encoding="utf-8", env=env,
                       timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(r.stdout.splitlines()) <= 40
    site = tmp_path / "web" / "public" / "data"
    # manifest + overview + 4 published markets; btc is on publish.hold (Owner hold 2026-12-18) - raise to 7 / 1 btc page when lifted
    assert (site / "manifest.json").exists() and len(list(site.glob("*.json"))) == 6
    assert len(list(site.glob("btc.*.json"))) == 0
    assert not (tmp_path / "ledger").exists() or not any((tmp_path / "ledger").rglob("*.jsonl"))
    for step in ("fetch", "compute", "forecast", "ledger", "publish"):
        assert re.search(rf"^\s+{step}\s+(ok|degraded)", r.stdout, re.M), r.stdout
    assert subprocess.run([sys.executable, str(REPO / "econ.py"), "publish", "--scan", "--out-dir", str(tmp_path)],
                          capture_output=True, text=True, env=env, timeout=60).returncode == 0


def test_update_missing_key_degrades_not_crashes(synth_store, tmp_path, monkeypatch):
    from econ.publish.update import run

    monkeypatch.delenv("FRED_API_KEY", raising=False)
    monkeypatch.setattr("econ.connectors.fred.have_key", lambda: False)
    res = run("2026-11-20", Paths(data=synth_store.data, out_dir=tmp_path), dry_run=False, write_site=True,
              source="fred")
    assert res["steps"]["fetch"]["status"] == "degraded" and "skipped" in res["steps"]["fetch"]["note"]
    assert res["code"] == 0 and res["steps"]["publish"]["status"] == "ok"
    h = json.loads((tmp_path / "ledger" / "health.json").read_text(encoding="utf-8"))
    assert any(v["status"] == "degraded" and "skipped" in v["note"] for v in h["sources"].values())


def test_update_empty_store_fails_softly(tmp_path):
    from econ.publish.update import run

    res = run("2026-11-20", Paths(data=tmp_path / "empty", out_dir=tmp_path), dry_run=True)
    assert res["code"] == 1
    assert res["steps"]["publish"]["status"] in ("failed", "skipped")

# ------------------------------------------------------------------ btc (T017)
BTC_DRV = [Driver(indicator="btc_onchain_valuation", label_vi="x", contribution=0.2, direction="up"),
           Driver(indicator="btc_sentiment", label_vi="y", contribution=-0.1, direction="down")]


def test_btc_medium_is_band_with_secondary_p_up_and_low_note():
    t = narrative.horizon_text("btc", hf("medium", 0.62, "Low", (-0.3, 0.1, 0.6), BTC_DRV), "2026-11-24", PH)
    assert "-30.0% (p10) đến +60.0% (p90), trung vị +10.0%" in t
    assert "Trung vị của dải là +10.0%" in t
    assert "xác suất giá tăng trong 6-12 tháng tới là 62%, không phải kết luận chính" in t
    assert PH["btc"]["low_confidence"] in t and t.index("(p10)") < t.index("62%")
    assert narrative._cap(PH["btc_drivers"]["btc_onchain_valuation"]) in t and "{" not in t and not narrative.banned(t, PH)


def test_btc_medium_negative_sign_consistency():
    t = narrative.horizon_text("btc", hf("medium", 0.4, "Low", (-0.6, -0.1, 0.3), BTC_DRV), "2026-11-24", PH)
    assert "trung vị -10.0%" in t and "Trung vị của dải là -10.0%" in t


def test_btc_short_has_p_up_and_driver_direction_from_sign():
    down = [Driver(indicator="btc_sentiment", label_vi="y", contribution=-0.4, direction="down")]
    t = narrative.horizon_text("btc", hf("short", 0.3, "Low", drivers=down), "2026-11-24", PH)
    assert "30%" in t and PH["prob_phrase"]["b30_45"] in t and PH["btc"]["low_confidence"] in t
    assert narrative._cap(PH["btc_drivers"]["btc_sentiment"]) + " đang gây áp lực giảm." in t
    med = narrative.horizon_text("btc", hf("short", 0.7, "Med", drivers=BTC_DRV), "2026-11-24", PH)
    assert PH["btc"]["low_confidence"] not in med


def test_btc_page_footers_by_source_and_risk_notes():
    hs = [hf("short")]
    full = narrative.page_text("btc", hs, "2026-11-24", PH, {"alternative_me", "coinmetrics", "fred"})
    for k in ("alternative_me", "coinmetrics", "fred"):
        assert PH["footer"][k] in full
    assert PH["risk"]["crypto"] in full and PH["risk"]["btc_cycle"] in full and PH["disclaimer"] in full
    part = narrative.page_text("btc", hs, "2026-11-24", PH, {"coinmetrics"})
    assert PH["footer"]["coinmetrics"] in part and PH["footer"]["alternative_me"] not in part
    assert PH["footer"]["fred"] not in part
    other = narrative.page_text("gold", hs, "2026-11-24", PH)  # existing markets unchanged
    assert PH["footer"]["fred"] in other and PH["risk"]["crypto"] not in other


def test_btc_published_page_contract_and_license(built):
    paths, _ = built
    raw = next(paths.site.glob("btc.*.json")).read_text(encoding="utf-8")
    page = MarketPage.model_validate_json(raw)
    assert page.market == "btc" and {h.key for h in page.horizons} == {"short", "medium"}
    assert page.schema_version == "1.2.0"
    med = next(h for h in page.horizons if h.key == "medium")
    if med.skill_state == "ok":
        assert "(p10)" in med.narrative_vi and PH["btc"]["long_secondary"].split("{")[0] in med.narrative_vi
    else:  # B1: model P(up) withheld, no secondary
        assert med.p_up is None and PH["btc"]["long_secondary"].split("{")[0] not in med.narrative_vi
    for k in ("alternative_me", "coinmetrics"):
        assert PH["footer"][k] in page.narrative_vi
    assert PH["risk"]["crypto"] in page.narrative_vi
    specs = registry.load()
    for iid in ("btc_usd", "stable_supply"):
        assert specs[iid].license_class == "internal"
    by = {s.id: s for s in page.series}
    assert by["btc_usd"].values == [] and by["btc_usd"].dates == []
    assert "stable_supply" not in by and "stable_supply" not in raw
    assert by["btc_liquidity"].values == []  # composite fed by stable_supply stays level-free
    # sign consistency: text vs published numbers
    for h in page.horizons:
        if h.skill_state == "no_skill":
            assert h.p_up is None and narrative.pct(h.base_rate.p_up) in h.narrative_vi
        elif h.key == "medium":
            assert (f"{h.return_band.p50 * 100:+.1f}%" in h.narrative_vi)
        else:
            assert narrative.pct(h.p_up) in h.narrative_vi


def test_btc_license_scan_catches_leaks(built, tmp_path):
    paths, _ = built
    site = tmp_path / "s"
    shutil.copytree(paths.site, site)
    f = next(site.glob("btc.*.json"))
    js = json.loads(f.read_text(encoding="utf-8"))
    for s in js["series"]:
        if s["id"] == "btc_usd":
            s["values"], s["dates"] = [60000.0], ["2026-01-01"]
    f.write_text(json.dumps(js), encoding="utf-8")
    assert any("btc_usd" in p for p in scan(site))


def test_btc_overview_summary(built):
    paths, _ = built
    ov = Overview.model_validate_json(next(paths.site.glob("overview.*.json")).read_text(encoding="utf-8"))
    m = next(x for x in ov.markets if x.id == "btc")
    assert m.page == "/btc" and m.confidence_medium == "Low"
    assert all(c.level is None for c in ov.composites if c.license == "internal")



def test_return_band_log_to_simple_expm1():
    """B2: model quantiles are log returns; published band + narrative must carry simple returns."""
    import math
    b = narrative.simple_band(ReturnBand(p10=math.log(0.545), p50=math.log(2.25), p90=math.log(9.66)))
    assert (narrative.ret(b.p10), narrative.ret(b.p50), narrative.ret(b.p90)) == ("-45.5%", "+125.0%", "+866.0%")
    ph = PH
    h = hf("medium", 0.6, band=(math.log(0.545), math.log(2.25), math.log(9.66)))
    txt = narrative.horizon_text("btc", h.model_copy(update={"return_band": b}), "2026-11-24", ph)
    for s in ("-45.5%", "+125.0%", "+866.0%"):
        assert s in txt
    assert "+225" not in txt and "+227" not in txt


def test_published_json_band_matches_narrative_simple(built):
    paths, _ = built
    for f in paths.site.glob("btc.*.json"):
        page = MarketPage.model_validate_json(f.read_text(encoding="utf-8"))
        for h in page.horizons:
            if h.key == "medium":
                b = h.return_band
                assert b.p10 > -1  # simple return can never be <= -100%
                for v in (b.p10, b.p50, b.p90) if h.skill_state == "ok" else (b.p10, b.p90):
                    assert narrative.ret(v) in h.narrative_vi


# ------------------------------------------------------------------ no_skill + attribution (T021, B1/B5)
BASE = BaseRate(window="full_history", start="2011-01-31", end="2026-05-31", n=190, n_indep=63, p_up=0.62)


def hns(key="short", band=(-0.2, 0.05, 0.4), drivers=None) -> HorizonForecast:
    h = hf(key, 0.7, "Low", band, drivers)
    return h.model_copy(update={"skill_state": "no_skill", "p_up": None, "base_rate": BASE,
                                "band_source": "climatology", "skill_fail": ["pinball_skill_clim<=0"]})


def test_no_skill_schema_rules():
    HorizonForecast.model_validate({**hns().model_dump(), "narrative_vi": ""})
    for bad in ({"p_up": 0.7}, {"base_rate": None}, {"confidence": "Med"}):
        with pytest.raises(ValueError):
            HorizonForecast.model_validate({**hns().model_dump(), "narrative_vi": "", **bad})
    with pytest.raises(ValueError):
        HorizonForecast.model_validate({**hf().model_dump(), "p_up": None})


@pytest.mark.parametrize("market", ["btc", "gold"])
@pytest.mark.parametrize("key", ["short", "medium"])
def test_no_skill_text_hides_model_p_up(market, key):
    d = [Driver(indicator="btc_sentiment", label_vi="y", contribution=-0.4, direction="down")]
    t = narrative.horizon_text(market, hns(key, drivers=d), "2026-11-24", PH)
    assert "62%" in t and "-20.0%" in t and "+40.0%" in t  # climatology base rate + band
    assert "70%" not in t and "xác suất giá tăng trong" not in t and "{" not in t
    assert not any(v in t for v in PH["prob_phrase"].values())
    assert "Tín hiệu hiện tại" in t and not narrative.banned(t, PH)
    assert narrative.market_label(hns(key), PH) == narrative.no_skill_label(PH)


def test_btc_medium_no_skill_is_band_only_with_caveat():
    d = [Driver(indicator="btc_sentiment", label_vi="y", contribution=-0.4, direction="down")]
    h = hns("medium", band=(-0.49, 0.83, 7.69), drivers=d)
    t = narrative.horizon_text("btc", h, "2026-11-24", PH)
    assert h.p_up is None and h.band_source == "climatology" and h.skill_state == "no_skill"
    assert PH["btc"]["climatology_caveat"] in t and t.count(PH["btc"]["climatology_caveat"]) == 1
    assert "62%" in t and "-49.0%" in t and "+769.0%" in t
    assert "xác suất giá tăng trong" not in t and "70%" not in t and not narrative.banned(t, PH)
    assert not any(v in t for v in PH["prob_phrase"].values())
    # the caveat is BTC-medium only: neither the short horizon nor other markets carry it
    assert PH["btc"]["climatology_caveat"] not in narrative.horizon_text("btc", hns("short"), "2026-11-24", PH)
    assert PH["btc"]["climatology_caveat"] not in narrative.horizon_text("gold", h, "2026-11-24", PH)


def test_ok_low_keeps_p_up_visible_and_btc_caveat_after_climatology_band():
    h = hf("medium", 0.62, "Low", (-0.49, 0.83, 7.69)).model_copy(update={"band_source": "climatology"})
    t = narrative.horizon_text("btc", h, "2026-11-24", PH)
    assert "62%" in t and PH["btc"]["long_secondary"].split("{")[0] in t
    assert t.index(PH["medium"]["climatology_band"]) < t.index(PH["btc"]["climatology_caveat"])
    assert narrative.market_label(h, PH) == PH["prob_phrase"][narrative.band(0.62)]


def test_no_skill_published_page_and_climatology_band(synth_store, tmp_path):
    from econ.models.run import MarketRun
    from econ.publish import build_files

    paths = Paths(data=synth_store.data, ledger=tmp_path / "ledger", site=tmp_path / "data")
    import math

    from econ import models

    runs = models.forecast_all("2026-11-20", paths)
    r = next(x for x in runs if x.market == "btc")
    assert isinstance(r, MarketRun)
    log = {"p05": -1.0, "p10": math.log(0.8), "p50": math.log(1.05), "p90": math.log(1.4), "p95": 0.5}
    for hk in ("short", "medium"):
        r.reports[hk] = {**r.reports.get(hk, {}), "skill_state": "no_skill", "skill_fail": ["calib_slope<=0"],
                         "band_source": "climatology",
                         "climatology": {"window": "full_history", "start": "2011-01-31", "end": "2026-05-31", "n": 190,
                                         "n_indep": 63, "p_up": 0.62, "log_quantiles": log}}
    for h in r.horizons:
        h.return_band = ReturnBand(p10=log["p10"], p50=log["p50"], p90=log["p90"])
        h.confidence = "Low"
    with pytest.MonkeyPatch.context() as mp:  # btc is on publish.hold; this test checks its page contract
        real = publish_mod.cfg
        mp.setattr(publish_mod, "cfg", lambda p, d=None, *a, **k: [] if p == "publish.hold" else real(p, d, *a, **k))
        files = build_files("2026-11-20", paths, runs=runs)
    page = MarketPage.model_validate_json(files["btc"])
    for h in page.horizons:
        assert h.skill_state == "no_skill" and h.p_up is None and h.band_source == "climatology"
        assert h.base_rate.p_up == 0.62 and h.base_rate.n_indep == 63
        assert (h.return_band.p10, h.return_band.p50, h.return_band.p90) == (-0.2, 0.05, 0.4)  # expm1 of log
        assert "62%" in h.narrative_vi and "70%" not in h.narrative_vi
        assert PH["btc"]["long_secondary"].split("{")[0] not in h.narrative_vi
    ov = Overview.model_validate_json(files["overview"])
    m = next(x for x in ov.markets if x.id == "btc")
    assert m.p_up_short is None and m.p_up_medium is None and m.label == narrative.no_skill_label(PH)
    assert m.skill_state_short == "no_skill"
    assert b'"p_up":null' in files["btc"]
    for o in ov.markets:
        assert (o.p_up_short is None) == (o.skill_state_short == "no_skill")


def test_scan_flags_no_skill_with_p_up(built, tmp_path):
    paths, _ = built
    site = tmp_path / "s"
    shutil.copytree(paths.site, site)
    f = next(site.glob("btc.*.json"))
    js = json.loads(f.read_text(encoding="utf-8"))
    js["horizons"][0].update(skill_state="no_skill", p_up=0.7)
    f.write_text(json.dumps(js), encoding="utf-8")
    assert any("no_skill" in p for p in scan(site))


def test_every_series_has_attribution_and_overview_credits(built):
    paths, _ = built
    for f in paths.site.glob("*.json"):
        if f.name == "manifest.json":
            continue
        js = json.loads(f.read_text(encoding="utf-8"))
        for s in js.get("series", []):
            assert s["attribution"].strip(), f"{f.name}:{s['id']}"
    btc = MarketPage.model_validate_json(next(paths.site.glob("btc.*.json")).read_text(encoding="utf-8"))
    blob = " ".join(btc.attributions)
    assert "Coin Metrics" in blob and "alternative.me" in blob
    ov = Overview.model_validate_json(next(paths.site.glob("overview.*.json")).read_text(encoding="utf-8"))
    assert set(btc.attributions) <= set(ov.attributions) and ov.attributions


def test_medium_flat_skew_below_one_point():
    t = narrative.horizon_text("oil", hf("medium", 0.5, "Low", (-0.1, 0.004, 0.1)), "2026-11-24", PH)
    assert "gần mức không" in t and "kết quả thấp hơn dải" not in t and "kết quả cao hơn dải" not in t
