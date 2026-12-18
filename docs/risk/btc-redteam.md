# Red-team: BTC market (btc_composite_ridge v1, narrative, /btc page) - 2026-12-18, for G1
**Verdict: FAIL as published -> pass-with-conditions once B1-B5 are fixed.** Recommendation: **ship-with-changes** (hold the page until then).
Evidence read: model card (full-FRED run), ADR 0002, notes N007/N008, phrases.vi.yaml, content/indicators.vi.yaml, narrative.py,
MarketPage.tsx, vi.ts, btc.ad54428a.json (keys/narrative only), methodology.md. No data/ read.

## 1. Should a Low p_up with reliability slope -4 be published? No.
Slope < 0 means the model's deviation from the base rate points the wrong way OOS (short holdout n_eff 19, BSS -0.20 vs RW,
-0.09 vs clim; medium slope -5.4, pinball skill vs clim < 0). Showing it is worse than showing climatology. Live short: drivers sum
to -0.083 (model is *below* base rate) yet the headline reads "nghiêng về tăng (57%)" - the up-lean is pure intercept.
Rule (proposed, a priori, all markets): `skill_state = no_skill` when label Low AND (BSS_clim <= 0 OR slope <= 0 OR pinball skill <= 0).
In no_skill: headline = training-window base rate + unconditional quantiles; no prob_phrase; no ProbBar; model p_up withheld
(ledger keeps it, so the track record continues); drivers shown as "tín hiệu hiện tại", not as reasons for the number.
Wording consequences (content-editor to finalise; new keys `short.no_skill`, `medium.no_skill`):
- short: "Bitcoin, 1-3 tháng tới: mô hình chưa có kỹ năng dự báo (độ tin cậy Thấp). Tham khảo tần suất lịch sử: giá tăng trong
  {p_clim} số giai đoạn 3 tháng; dải lịch sử {p10} đến {p90} (tính đến {asof})." - drop "nghiêng về tăng/giảm" entirely.
- medium: same pattern with the 12m historical band; delete `btc.long_secondary` (76% P(up)) while no_skill.
- Climatology window must be fixed before looking (Owner decision): expanding since 2011 carries hyper-growth drift.

## 2. Compliance of the VI copy
OK: disclaimer present (twice: risk.crypto + disclaimer - harmless); banned words absent; confidence "Thấp" + n_eff + skill visible;
internal series (btc_usd, btc_liquidity/stable_supply/VIX) publish 0 values, internal panel text correct; DefiLlama not shown.
FAIL: (a) return band is a **log** return printed as simple %: short p90 "+65.8%" is really +93%, medium p90 "+226.8%" is really
+866%, p50 "+81.1%" is +125%, p10 "-60.6%" is -45.5% (narrative.ret + web fmtPct; site-wide, BTC worst). (b) Medium scenario
sentence: "Nếu hoạt động mạng lưới ... tiếp tục như hiện nay thì lợi suất có thể tiến gần +226.8%" while the same driver
"đang gây áp lực giảm" -> text contradicts the model (charter breach). (c) skew.pos says "hơi lệch về phía tăng" for a +81% median.
(d) Coin Metrics/alternative.me series have `attribution: ""` -> charts show "Nguồn: -" (ADR 0002: credit next to chart; CC BY needs it).
Minor: explainer calls F&G a contrarian signal, but its coefficient is negative at 3m and positive at 12m; driver sentence starts
lower-case; methodology.md still says btc driver ids are placeholders; no tail/drawdown line (skill requires it separately).

## 3. Scenarios (judgemental bands anchored to approx. post-2015 frequencies; overlapping, need not sum to 100%)
| Horizon | Scenario: trigger -> path -> first signs | Band | What the site would show |
|---|---|---|---|
| 1-3m | Liquidity/ETF outflow shock: ETF net outflows 2+ wks + VIX > 30 / NFCI > 0 -> BTC -25..-45% | 15-25% | Little change: liquidity contribution ~0.02, monthly refit; p10 breached |
| 1-3m | Regulation / exchange failure / stablecoin de-peg: halted withdrawals, peg < 0.98 -> -20..-50% in days | 5-10% | Nothing until 2d lag; no feature covers it; Bitstamp-only target may gap |
| 1-3m | Nasdaq decoupling: BTC falls while NDX flat (or reverse) for 4+ wks | 10-20% | Not modelled (no equity input); us_equities page and btc page diverge silently |
| 1-3m | Opposite of model: momentum melt-up +40% while drivers net negative | 15-25% | Old copy "nghiêng về tăng" right for the wrong reason; no_skill copy stays neutral |
| 6-12m | Halving-cycle bear extends (2024 halving, 3-4 obs only): -40% or worse from origin | 15-25% | Medium band (log-misread) implies +125% median; reader anchors on it |
| 6-12m | Macro recession / risk-off with equities -20%: correlations -> 1 | 15-25% | Liquidity composite moves late (NFCI weekly, z-scored) |
| 6-12m | Structural bid (ETF/sovereign/treasury adoption): +100% | 10-20% | Inside p90 either way; band too wide to inform |

## 4. Pre-mortem: "12 months on, the /btc page embarrassed us"
1. Readers took "+226.8% p90 / +81% median" as a forecast; BTC fell 40% (log-as-simple + hyper-growth drift). Mitigation: B2, B4.
2. "nghiêng về tăng (57%)" shown through a drawdown from an anti-calibrated model. Mitigation: B1. Monitor: rolling slope/BSS per release.
3. Narrative said a falling driver leads to the upside scenario - screenshot shared as proof the text is nonsense. Mitigation: B3.
4. Coin Metrics complains about missing per-chart credit or monetisation flips CC BY-NC. Mitigation: B5; ADR 0002 consequence logged.
5. A v2 "fixed" on the twice-seen holdout and was promoted on in-sample luck. Mitigation: v2 pre-registered, new holdout, trial count 2.

## 5. G1 issues (B = blocking, logged as notes; N = non-blocking)
| # | Sev | Issue | Owner |
|---|---|---|---|
| B1 | high | no_skill state: withhold model p_up/prob_phrase/ProbBar/secondary P(up) when Low+slope<=0 or BSS_clim<=0 | quant (flag) -> platform (schema/narrative) -> content-editor (phrases) -> frontend |
| B2 | high | log returns printed as simple %: convert quantiles with expm1 before publish (all markets) | quant / platform |
| B3 | high | medium scenario/skew text contradicts driver sign and magnitude | content-editor + platform |
| B4 | med-high | medium band worse than climatology (pinball < 0): show fixed-window climatology band; Owner picks window a priori | quant + Owner |
| B5 | med | per-series attribution empty for Coin Metrics / alternative.me | platform (from sources.yaml) |
| N1 | med | N008 min_train 36->120 side effect; holdout seen twice -> v2 needs new pre-registration | quant |
| N2 | low | NFCI/USD latest-only = pseudo-real-time; flatters only, conclusion robust | data-engineer |
| N3 | low | Add P(drawdown > 30% in 3m / > 50% in 12m) climatology line | quant + content-editor |
| N4 | low | F&G "contrarian" explainer; methodology placeholder sentence; lower-case driver sentence | content-editor |
| N5 | low | N007 load_env in cmd_fetch | data-engineer |
