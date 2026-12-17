# 0002 - Market id `btc` (schema_version 1.1.0)

## Status
Accepted (T013, Owner decision: BTC only, ids lower_snake). Supersede, never rewrite.

## Context
Crypto joins the four live markets. The contract (MarketId in schemas.py, Market in models/spec.py,
registry markets) is a closed Literal.

## Decision
Add `btc` to all three Literals. Additive -> minor bump 1.0.0 -> 1.1.0. Existing 1.0.x files stay valid.
BTC indicators in config/indicators.yaml; `btc_usd` and `stable_supply` are `internal` (never published as
level/delta/history); coinmetrics/alternative_me rows are `attributed` (credit next to chart).

## Migration note
Consumers: `market` may now be `"btc"`. Regenerate TS types with `npm run gen:types` (web/); generated files are
gitignored. Switch statements over market ids in web/ need a `btc` branch (T017/UI).

## Alternatives considered
Generic `crypto` id (rejected: Owner chose BTC only); major bump (rejected: nothing removed).

## Consequences
Coinmetrics CC BY-NC: any ads/monetisation flips its rows to internal.
