import { Link } from "react-router-dom";
import { vi } from "../i18n/vi";
import { useFile } from "../lib/hooks";
import { fmtNum } from "../lib/format";
import { ConfidenceBadge, Disclaimer, Loading, NoSkillBadge, ProbBar } from "../components/Ui";
import type { Overview } from "../types/overview";

/** Neutral-directional level 1..5 from percentile (0-100), 20-point bins. */
const lvl = (p: number) => Math.min(5, Math.max(1, Math.floor(p / 20) + 1));

export function OverviewPage() {
  const { data, error } = useFile<Overview>("overview");
  if (!data) return <Loading error={error} />;
  return (
    <>
      <h1>{vi.nav.overview}</h1>
      <h2>{vi.composites}</h2>
      <div className="grid">
        {data.composites.map((c) => (
          <article className="card composite" data-level={lvl(c.percentile)} key={c.id}>
            <h3>{c.name_vi}</h3>
            <p className="big lvl-text">{c.label}</p>
            <div className="meter" role="img" aria-label={vi.meterAria(lvl(c.percentile), c.label)}>
              {[1, 2, 3, 4, 5].map((i) => (
                <span key={i} className={i <= lvl(c.percentile) ? "on" : ""} />
              ))}
            </div>
            {c.license === "internal" || c.level == null ? (
              <p className="muted">{vi.internalSignal}</p>
            ) : (
              <p className="num">
                {vi.level}: {fmtNum(c.level)}
              </p>
            )}
            <p className="num muted">
              {vi.percentile}: {c.percentile.toFixed(0)}
            </p>
          </article>
        ))}
      </div>
      <h2>{vi.markets}</h2>
      <div className="grid">
        {data.markets.map((m) => (
          <Link className="card link" key={m.id} to={`/${m.id}`}>
            <h3>{m.name_vi}</h3>
            <p className="big">{m.label}</p>
            {([
              ["short", vi.short, m.p_up_short, m.skill_state_short, m.confidence_short],
              ["medium", vi.medium, m.p_up_medium, m.skill_state_medium, m.confidence_medium],
            ] as const).map(([k, name, p, st, conf]) => (
              <div key={k}>
                {st === "no_skill" || p == null ? (
                  <p data-testid={`no-skill-${m.id}-${k}`}>
                    {name}: <NoSkillBadge />
                  </p>
                ) : (
                  <ProbBar p={p} label={`${name} ${vi.pUp}`} />
                )}
                <ConfidenceBadge level={conf} />
              </div>
            ))}
          </Link>
        ))}
      </div>
      <Disclaimer />
    </>
  );
}
