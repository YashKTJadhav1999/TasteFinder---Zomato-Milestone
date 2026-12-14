import { useLayoutEffect, useRef, useState } from "react";
import { bandFor, budgetName, count, cx, rupees, splitList } from "../format";
import type { BudgetOption, Recommendation } from "../types";
import { RatingPill } from "./Controls";
import { Icon } from "./Icon";

const MAX_CUISINE_CHIPS = 3;

export function RecommendationCard({ rec, rank, budgets }: { rec: Recommendation; rank: number; budgets: BudgetOption[] }) {
  const top = rank === 1;
  const cuisines = splitList(rec.cuisine);
  const shown = cuisines.slice(0, MAX_CUISINE_CHIPS);
  const hidden = cuisines.slice(MAX_CUISINE_CHIPS);
  const band = bandFor(rec.estimated_cost_for_two, budgets);

  // "Read more" only when the explanation is actually clamped.
  const textRef = useRef<HTMLParagraphElement>(null);
  const [expanded, setExpanded] = useState(false);
  const [overflows, setOverflows] = useState(false);
  useLayoutEffect(() => {
    const el = textRef.current;
    if (el && !expanded) setOverflows(el.scrollHeight > el.clientHeight + 1);
  }, [rec.explanation, expanded]);

  return (
    <article
      className={cx("card rec-card", top && "top")}
      style={{ animationDelay: `${(rank - 1) * 40}ms` }}
      aria-labelledby={`rec-${rec.id}`}
    >
      <div className="rec-top">
        <div className="rec-title">
          <div className="rec-badges">
            <span className="rank num">#{rank}</span>
            {top && (
              <span className="pill top-pick"><Icon name="sparkle" size="sm" />Top pick</span>
            )}
          </div>
          <h3 id={`rec-${rec.id}`}>{rec.name}</h3>
          <div className="loc body-sm muted"><Icon name="pin" size="sm" /><span>{rec.location}</span></div>
        </div>
        <div className="rec-rating">
          <RatingPill value={rec.rating} />
          {rec.votes > 0 && <span className="body-sm muted num">{count(rec.votes)} vote{rec.votes === 1 ? "" : "s"}</span>}
        </div>
      </div>

      <div className="rec-meta">
        <div className="chips">
          {shown.map((c) => <span key={c} className="chip">{c}</span>)}
          {hidden.length > 0 && <span className="chip num" title={hidden.join(", ")}>+{hidden.length}</span>}
        </div>
        <div className="rec-facts">
          <span className="cost label-md num">{rupees(rec.estimated_cost_for_two)} for two</span>
          {band && <span className="tag">{budgetName(band)}</span>}
          {rec.online_order && <span className="feature"><Icon name="bag" />Online order</span>}
          {rec.book_table && <span className="feature"><Icon name="calendar" />Table booking</span>}
        </div>
      </div>

      <div className="why">
        <span className="label-sm accent">Why it fits</span>
        <p ref={textRef} className={cx("why-text", !expanded && "clamp")}>{rec.explanation}</p>
        {(overflows || expanded) && (
          <button type="button" className="btn-text sm" aria-expanded={expanded} onClick={() => setExpanded((x) => !x)}>
            {expanded ? "Show less" : "Read more"}
          </button>
        )}
      </div>
    </article>
  );
}
