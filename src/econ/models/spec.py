"""config/models.yaml -> validated ModelsConfig (targets, horizons, pinned params, model families)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from ..common import CONFIG, EconError, load_yaml

Market = Literal["global_macro", "us_equities", "gold", "oil", "btc"]


class _C(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConfidenceRule(_C):
    low_below_n_eff: int = 15
    high_min_n_eff: int = 30
    high_max_p: float = 0.05
    high_slope: tuple[float, float] = (0.8, 1.2)


SkillMetric = Literal["bss_clim", "bss_rw", "calib_slope", "pinball_skill_clim", "pinball_skill_rw"]
Horizon = Literal["short", "medium"]


class SkillStateRule(_C):
    """B1 harm-only (docs/risk/btc-redteam.md s1, docs/adr/0003, Owner 2026-12-18), all markets: skill_state =
    no_skill iff the published confidence label is in `labels` AND there is evidence of HARM: calib_slope <= 0
    (anti-calibrated) OR pinball_skill_clim <= 0 (band worse than climatology). A missing/NaN trigger metric counts
    as no evidence = no_skill. bss_clim is deliberately not a trigger: not beating climatology ships as label Low
    with P(up) visible (charter); bss_clim stays published as information. Thresholds are a priori round 0."""
    labels: list[Literal["High", "Med", "Low"]] = Field(default_factory=lambda: ["Low"])
    no_skill_if_le: dict[SkillMetric, float] = Field(
        default_factory=lambda: {"calib_slope": 0.0, "pinball_skill_clim": 0.0})


class Defaults(_C):
    origin: str = "month_end"
    seed: int = 20261124
    min_train_months: int = Field(120, ge=12)
    min_train_floor: int = Field(36, ge=12)
    holdout_years: int = Field(5, ge=1)
    scheme: Literal["expanding"] = "expanding"
    evaluation: Literal["non_overlapping"] = "non_overlapping"
    ensemble: str = "equal_weight"
    calibration: str = "none_yet"
    confidence: ConfidenceRule = Field(default_factory=ConfidenceRule)
    skill_state: SkillStateRule = Field(default_factory=SkillStateRule)
    # unconditional log-return quantiles exposed per horizon (climatology); must include 0.1/0.5/0.9 (the band)
    climatology_taus: tuple[float, ...] = (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)

    @model_validator(mode="after")
    def _taus(self):
        t = self.climatology_taus
        if list(t) != sorted(set(t)) or not all(0 < x < 1 for x in t) or not {0.1, 0.5, 0.9} <= set(t):
            raise ValueError("climatology_taus must be increasing in (0,1) and include 0.1, 0.5, 0.9")
        return self


class HorizonSpec(_C):
    months: int = Field(ge=1)
    window: Literal["1-3m", "6-12m"]
    l2: float = Field(gt=0)


class TargetSpec(_C):
    indicator: str
    note: str = ""


class ModelFamily(_C):
    version: int = Field(1, ge=1)
    card: str
    status: Literal["challenger", "champion", "retired"] = "challenger"
    markets: list[Market] = Field(min_length=1)
    horizons: list[Literal["short", "medium"]] = Field(min_length=1)
    features: list[str] = Field(min_length=1)
    # climatology window per horizon: `training` = labels on the model's origin grid known at the as-of date
    # (default); `full_history` = every month-end origin since the target's first observation (still as-of).
    climatology_window: dict[Horizon, Literal["training", "full_history"]] = Field(default_factory=dict)
    # published return band per horizon: `model` (default) or `climatology` (forces confidence Low; the ledger
    # keeps the model's own quantiles so its track record continues).
    published_band: dict[Horizon, Literal["model", "climatology"]] = Field(default_factory=dict)


class ModelsConfig(_C):
    version: int = 1
    defaults: Defaults = Field(default_factory=Defaults)
    horizons: dict[Literal["short", "medium"], HorizonSpec]
    baselines: list[str] = Field(default_factory=lambda: ["random_walk", "climatology"])
    targets: dict[Market, TargetSpec]
    models: dict[str, ModelFamily] = Field(min_length=1)

    def model_id(self, family: str, market: str, horizon: str) -> str:
        return f"{market}.{horizon}.{family}.v{self.models[family].version}"

    def family_for(self, market: str) -> str:
        """First non-retired family serving `market` (v1: one family, equal-weight ensembles come later)."""
        for name, f in self.models.items():
            if market in f.markets and f.status != "retired":
                return name
        raise EconError(f"no model configured for market '{market}'")


def load(config_dir=None, specs: dict | None = None, composite_ids=None) -> ModelsConfig:
    """Load + validate; target indicators must exist in the registry, features must be composite ids."""
    raw = load_yaml((config_dir or CONFIG) / "models.yaml")
    try:
        cfg = ModelsConfig(**raw)
    except (ValidationError, TypeError) as e:
        raise EconError("config/models.yaml invalid: " + " | ".join(str(e).splitlines()[:4])) from None
    errs = []
    if specs is not None:
        errs += [f"target {m}: unknown indicator '{t.indicator}'" for m, t in cfg.targets.items()
                 if t.indicator not in specs]
    if composite_ids is not None:
        for name, f in cfg.models.items():
            errs += [f"{name}: unknown composite feature '{x}'" for x in f.features if x not in composite_ids]
    for name, f in cfg.models.items():
        errs += [f"{name}: market {m} has no target" for m in f.markets if m not in cfg.targets]
        errs += [f"{name}: horizon {h} not configured" for h in f.horizons if h not in cfg.horizons]
        errs += [f"{name}: {k} for horizon {h} the family does not serve" for k in ("climatology_window", "published_band")
                 for h in getattr(f, k) if h not in f.horizons]
    if errs:
        raise EconError("config/models.yaml invalid:\n  " + "\n  ".join(errs[:10]))
    return cfg
