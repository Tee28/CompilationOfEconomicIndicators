"""Deterministic Vietnamese narrative: rulebook/phrases.vi.yaml templates + model numbers. No LLM, no randomness.

Every number and every band/direction word is derived from the HorizonForecast itself (p_up, return_band, driver
contribution signs), and the band is picked from the *rounded* percent that is printed, so text can never
contradict the published probability.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

from ..common import ROOT, load_yaml
from ..schemas import HorizonForecast, ReturnBand

PHRASES = ROOT / "rulebook" / "phrases.vi.yaml"
_SLOT = re.compile(r"\{(\w+)\}")
BAND_EDGES = ((85, "b85_100"), (70, "b70_85"), (55, "b55_70"), (45, "b45_55"), (30, "b30_45"), (15, "b15_30"))


@lru_cache(maxsize=4)
def _load(path: str) -> dict:
    return load_yaml(path)


def phrases(path=None) -> dict:
    return _load(str(path or PHRASES))


def band(p_up: float) -> str:
    """Band of the printed (rounded) percent, lower bound inclusive."""
    pct = round(p_up * 100)
    for edge, key in BAND_EDGES:
        if pct >= edge:
            return key
    return "b0_15"


def pct(x: float) -> str:
    return f"{round(x * 100):d}%"


def simple_band(b: ReturnBand) -> ReturnBand:
    """Model quantiles are LOG returns; the site shows SIMPLE returns: r = expm1(log r). Monotone, so order holds.
    This is the single conversion point (publish); horizon_text/ret and the JSON then use the same simple values."""
    return ReturnBand(p10=round(math.expm1(b.p10), 6), p50=round(math.expm1(b.p50), 6),
                      p90=round(math.expm1(b.p90), 6))


def ret(x: float) -> str:
    """x is a SIMPLE return (0.25 -> +25.0%)."""
    return f"{x * 100:+.1f}%"


def fill(template: str, **slots) -> str:
    need = set(_SLOT.findall(template))
    if need - set(slots):
        raise KeyError(f"unfilled slots {sorted(need - set(slots))} in '{template[:40]}'")
    return _SLOT.sub(lambda m: str(slots[m.group(1)]), template)


def _cap(x: str) -> str:
    return x[:1].upper() + x[1:]


def _driver_sentence(h: HorizonForecast, ph: dict, names: dict | None = None) -> tuple[str, str]:
    """(sentence, driver label) from the largest-|contribution| non-neutral driver.
    `names` (market-specific display names, e.g. ph["btc_drivers"]) override the registry label."""
    for d in sorted(h.drivers, key=lambda d: -abs(d.contribution)):
        if d.direction != "neutral":
            label = (names or {}).get(d.indicator) or d.label_vi or d.indicator
            return fill(ph["driver"][d.direction], driver=_cap(label)), label
    return ph["driver"]["none"], "các yếu tố hiện tại"


# Fallbacks when content-editor keys are absent (rulebook/phrases.vi.yaml: short.no_skill, medium.no_skill,
# medium.climatology_band, btc.climatology_caveat, no_skill.signals_prefix / no_skill.label). Same slots as documented in docs/risk/btc-redteam.md.
_FALLBACK = {
    "short.no_skill": "{market_name}, {horizon}: mô hình chưa có kỹ năng dự báo (độ tin cậy {confidence_vi}). Tham khảo "
                      "tần suất lịch sử: giá tăng trong {p_clim} số giai đoạn; dải lịch sử {p10} đến {p90} "
                      "(tính đến {asof}).",
    "medium.no_skill": "{market_name}, {horizon}: mô hình chưa có kỹ năng dự báo (độ tin cậy {confidence_vi}). Tham khảo "
                       "dải lịch sử (climatology): {p10} đến {p90}, trung vị {p50}; giá tăng trong {p_clim} số giai đoạn "
                       "(tính đến {asof}).",
    "medium.climatology_band": "Dải khí hậu/lịch sử toàn bộ dữ liệu, không phải dự báo của mô hình.",
    "no_skill.signals_prefix": "Tín hiệu hiện tại (không phải lý do của con số trên):",
    "no_skill.label": "Chưa có kỹ năng dự báo",
    "btc.climatology_caveat": "Lưu ý: dải này là phân phối lịch sử không điều kiện của toàn bộ dữ liệu Bitcoin, chịu ảnh "
                              "hưởng lớn của những năm tăng trưởng đột biến ban đầu. Đây không phải dự báo, và độ bất định "
                              "rất lớn; kết quả nằm ngoài dải vẫn có thể xảy ra.",
}


def _key(ph: dict, dotted: str) -> str:
    """Phrase by dotted key, falling back to the built-in text when the rulebook does not define it yet."""
    node = ph
    for part in dotted.split("."):
        node = node.get(part) if isinstance(node, dict) else None
        if node is None:
            return _FALLBACK[dotted]
    return node


def no_skill_label(ph: dict | None = None) -> str:
    return _key(ph or phrases(), "no_skill.label")


def _band_slots(h: HorizonForecast, common: dict) -> dict:
    b = h.return_band
    return dict(common, p10=ret(b.p10), p50=ret(b.p50), p90=ret(b.p90), band_label="climatology" if
                h.band_source == "climatology" else "mô hình",
                p_clim=pct(h.base_rate.p_up) if h.base_rate else "")


def _signals_sentence(h: HorizonForecast, ph: dict, names: dict | None = None) -> str:
    """no_skill: drivers are 'current signals', never reasons for a number."""
    live = [d for d in sorted(h.drivers, key=lambda d: -abs(d.contribution)) if d.direction != "neutral"]
    if not live:
        return ""
    parts = [fill(ph["driver"][d.direction], driver=_cap((names or {}).get(d.indicator) or d.label_vi or d.indicator))
             for d in live[:2]]
    return " ".join([_key(ph, "no_skill.signals_prefix"), *parts])


def horizon_text(market: str, h: HorizonForecast, asof: str, ph: dict | None = None) -> str:
    ph = ph or phrases()
    common = dict(market_name=ph["markets"][market]["name"], horizon=ph["horizons"][h.key],
                  asof=asof, confidence_vi=ph["confidence_vi"][h.confidence])
    names = ph["btc_drivers"] if market == "btc" else None
    if h.skill_state == "no_skill":
        # model P(up) is withheld: no prob_phrase, no secondary P(up); headline = climatology
        slots = _band_slots(h, common)
        head = fill(_key(ph, f"{h.key}.no_skill"), **slots)
        text = " ".join(x for x in (head, _signals_sentence(h, ph, names)) if x)
    else:
        text = _horizon_ok(market, h, common, ph)
    return _climatology_notes(market, h, text, ph)


def _climatology_notes(market: str, h: HorizonForecast, text: str, ph: dict) -> str:
    """Medium band from climatology is labelled as such; BTC adds its full-history caveat once (ADR 0003)."""
    if h.band_source == "climatology" and h.key == "medium":
        if h.skill_state != "no_skill":  # the no_skill template already states it is the climatology band
            text += " " + _key(ph, "medium.climatology_band")
        if market == "btc":
            text += " " + _key(ph, "btc.climatology_caveat")
    return text


def _horizon_ok(market: str, h: HorizonForecast, common: dict, ph: dict) -> str:
    if market == "btc":
        return _btc_text(h, common, ph)
    drv, label = _driver_sentence(h, ph)
    b = h.return_band
    if h.key == "short":
        parts = [fill(ph["short"]["headline"], prob_phrase=ph["prob_phrase"][band(h.p_up)], p_up=pct(h.p_up), **common),
                 ph["short"]["confidence_note"][h.confidence],
                 fill(ph["short"]["baseline_note"], n_eff=h.skill.n_eff), drv]
    else:
        sk = _skew(b.p50, ph)
        parts = [fill(ph["medium"]["headline"], p10=ret(b.p10), p50=ret(b.p50), p90=ret(b.p90), **common),
                 fill(ph["medium"]["skew"][sk], p50=ret(b.p50)),
                 fill(ph["medium"]["scenario"], p10=ret(b.p10), p90=ret(b.p90)), drv,
                 ph["short"]["confidence_note"][h.confidence]]
    return " ".join(parts)


def _skew(p50: float, ph: dict) -> str:
    """flat when |p50| < 1 percentage point (a 'skew' sentence would over-read noise)."""
    if abs(p50) < 0.01 and "flat" in ph["medium"]["skew"]:
        return "flat"
    return "pos" if p50 >= 0 else "neg"


def _btc_text(h: HorizonForecast, common: dict, ph: dict) -> str:
    """Bitcoin: short = P(up); medium = p10/p50/p90 band headline with P(up) only as a secondary note.
    Low confidence always carries the btc-specific caution; drivers use btc_drivers names + real contribution signs."""
    drv, label = _driver_sentence(h, ph, ph["btc_drivers"])
    b = h.return_band
    note = ph["btc"]["low_confidence"] if h.confidence == "Low" else ph["short"]["confidence_note"][h.confidence]
    if h.key == "short":
        return " ".join([fill(ph["short"]["headline"], prob_phrase=ph["prob_phrase"][band(h.p_up)], p_up=pct(h.p_up),
                              **common), note, fill(ph["short"]["baseline_note"], n_eff=h.skill.n_eff), drv])
    sk = _skew(b.p50, ph)
    return " ".join([fill(ph["btc"]["long_band"], p10=ret(b.p10), p50=ret(b.p50), p90=ret(b.p90), **common),
                     fill(ph["medium"]["skew"][sk], p50=ret(b.p50)),
                     fill(ph["medium"]["scenario"], p10=ret(b.p10), p90=ret(b.p90)), drv,
                     fill(ph["btc"]["long_secondary"], p_up=pct(h.p_up), horizon=common["horizon"]), note])


def page_text(market: str, horizons: list[HorizonForecast], asof: str, ph: dict | None = None,
              sources: frozenset | set | None = None) -> str:
    """`sources` = source ids feeding the page's model (btc only: drives attribution footers)."""
    ph = ph or phrases()
    parts = [*(h.narrative_vi for h in horizons), fill(ph["data_asof"], asof=asof)]
    if market == "btc":
        src = sources or set()
        parts += [ph["footer"][k] for k in ("fred", "alternative_me", "coinmetrics") if
                  k in src]
        parts += [ph["risk"]["crypto"], ph["risk"]["btc_cycle"]]
    else:
        parts.append(ph["footer"]["fred"])
    return " ".join([*parts, ph["disclaimer"]])


def market_label(h: HorizonForecast, ph: dict | None = None) -> str:
    ph = ph or phrases()
    if h.p_up is None:
        return no_skill_label(ph)
    return ph["prob_phrase"][band(h.p_up)]


def banned(text: str, ph: dict | None = None) -> list[str]:
    ph = ph or phrases()
    low = text.lower()
    return [w for w in ph["_meta"]["banned_words"] if w.lower() in low]
