import type { ReactNode } from "react";
import { budgetName, plural } from "../format";
import type { Options, Preferences, RecommendResponse } from "../types";
import { Icon, type IconName } from "./Icon";
import { RecommendationCard } from "./RecommendationCard";

/* ---------- shared pieces ---------- */

function Banner({ tone, icon, heading, children }: { tone: "ai" | "warn" | "error" | "info"; icon: IconName; heading: string; children: ReactNode }) {
  return (
    <div className={`banner ${tone}`} role={tone === "error" ? "alert" : undefined}>
      <div className="banner-head"><Icon name={icon} /><span className="label-md">{heading}</span></div>
      {children}
    </div>
  );
}

function SuggestionChip({ icon, children, onClick }: { icon: IconName; children: ReactNode; onClick: () => void }) {
  return (
    <button type="button" className="chip lg" onClick={onClick}>
      <Icon name={icon} />
      {children}
    </button>
  );
}

/** Applied-filter chips. Removing one patches the query and searches again. */
function FilterBar({ query, options, onPatch, onEdit }: { query: Preferences; options: Options; onPatch: (p: Partial<Preferences>) => void; onEdit: () => void }) {
  const chips: { label: string; remove?: Partial<Preferences> }[] = [
    { label: query.location || options.anywhere_label, remove: query.location ? { location: "" } : undefined },
    { label: budgetName(query.budget) },
  ];
  if (query.cuisine) chips.push({ label: query.cuisine, remove: { cuisine: "" } });
  if (query.min_rating > 0) chips.push({ label: `${query.min_rating.toFixed(1)}★+`, remove: { min_rating: 0 } });

  return (
    <div className="chips filter-bar">
      {chips.map((c) => (
        <span key={c.label} className="chip chip-input">
          <span>{c.label}</span>
          {c.remove && (
            <button type="button" className="chip-x" aria-label={`Remove ${c.label} filter`} onClick={() => onPatch(c.remove!)}>
              <Icon name="close" />
            </button>
          )}
        </span>
      ))}
      <button type="button" className="btn-text accent" onClick={onEdit}>Edit</button>
    </div>
  );
}

/* ---------- states ---------- */

export interface Example { icon: IconName; label: string; patch: Partial<Preferences> }

export const EXAMPLES: Example[] = [
  { icon: "bolt", label: "Cheap biryani in BTM", patch: { location: "BTM", budget: "low", cuisine: "Biryani" } },
  { icon: "sparkle", label: "Date night in Indiranagar", patch: { location: "Indiranagar", budget: "high", additional_preferences: "Romantic" } },
  { icon: "group", label: "Family dinner in Jayanagar", patch: { location: "Jayanagar", budget: "medium", additional_preferences: "Family-friendly" } },
];

export function InitialState({ onExample, disabled }: { onExample: (e: Example) => void; disabled?: boolean }) {
  return (
    <div className="card state">
      <span className="state-icon accent"><Icon name="sparkle" size="lg" /></span>
      <h2>Set your preferences and hit Get recommendations</h2>
      <p>Pick a Bangalore neighborhood, budget and vibe, or start with one of these popular cravings.</p>
      <div className="chips">
        {EXAMPLES.map((ex) => (
          <button key={ex.label} type="button" className="chip lg" disabled={disabled} onClick={() => onExample(ex)}>
            <Icon name={ex.icon} />
            {ex.label}
          </button>
        ))}
      </div>
    </div>
  );
}

export function LoadingState() {
  return (
    <div className="results-stack" aria-busy="true" aria-label="Loading recommendations">
      <div className="card skel-card">
        <div className="skel skel-line" style={{ width: "20%" }} />
        <div className="skel skel-line" />
        <div className="skel skel-line" style={{ width: "60%" }} />
      </div>
      <div className="list">
        {[0, 1, 2].map((i) => (
          <div key={i} className="card skel-card">
            <div className="skel-row"><div className="skel skel-title" /><div className="skel skel-pill" /></div>
            <div className="skel skel-line" style={{ width: "30%" }} />
            <div className="skel skel-block" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function ResultsState({ resp, query, options, onPatch, onEdit }: { resp: RecommendResponse; query: Preferences; options: Options; onPatch: (p: Partial<Preferences>) => void; onEdit: () => void }) {
  const n = resp.recommendations.length;
  const meta = `Ranked ${n} of ${resp.candidate_count} candidates · ${plural(resp.total_matches, "restaurant")} matched your filters`;
  return (
    <div className="results-stack">
      <div className="results-head">
        <h2 className="num">Top {n} recommendation{n === 1 ? "" : "s"}</h2>
        <FilterBar query={query} options={options} onPatch={onPatch} onEdit={onEdit} />
      </div>

      {resp.used_fallback ? (
        <Banner tone="warn" icon="warning" heading="Fallback mode">
          <p>{resp.message || "AI ranking unavailable. Showing top matches by rating and popularity."}</p>
          <p className="body-sm muted num">{meta}</p>
        </Banner>
      ) : (
        <Banner tone="ai" icon="sparkle" heading="AI summary">
          {resp.summary && <p>{resp.summary}</p>}
          <p className="body-sm muted num">{meta}</p>
        </Banner>
      )}

      <div className="list">
        {resp.recommendations.map((r, i) => (
          <RecommendationCard key={r.id || `${r.name}-${i}`} rec={r} rank={i + 1} budgets={options.budgets} />
        ))}
      </div>
    </div>
  );
}

export function EmptyState({ query, message, options, onPatch, onEdit }: { query: Preferences; message: string; options: Options; onPatch: (p: Partial<Preferences>) => void; onEdit: () => void }) {
  return (
    <div className="results-stack">
      <div className="results-head">
        <h2 className="num">0 recommendations</h2>
        <FilterBar query={query} options={options} onPatch={onPatch} onEdit={onEdit} />
      </div>
      <div className="card state">
        <span className="state-icon"><Icon name="plate" size="lg" /></span>
        <h2>No restaurants match these filters</h2>
        <p>{message || "Try loosening one of your constraints."}</p>
        <div className="chips">
          {query.min_rating > 3 && <SuggestionChip icon="star" onClick={() => onPatch({ min_rating: 3 })}>Lower minimum rating to 3.0</SuggestionChip>}
          {query.location && <SuggestionChip icon="pin" onClick={() => onPatch({ location: "" })}>Try {options.anywhere_label}</SuggestionChip>}
          {query.cuisine && <SuggestionChip icon="restaurant" onClick={() => onPatch({ cuisine: "" })}>Switch to All cuisines</SuggestionChip>}
        </div>
      </div>
    </div>
  );
}

export function ErrorState({ title, detail, onRetry }: { title: string; detail: string; onRetry?: () => void }) {
  return (
    <Banner tone="error" icon="error" heading="Error">
      <p className="banner-title">{title}</p>
      <p className="body-sm muted">{detail}</p>
      {onRetry && (
        <div className="actions">
          <button type="button" className="btn-secondary" onClick={onRetry}><Icon name="refresh" />Retry</button>
        </div>
      )}
    </Banner>
  );
}

export function UnavailableState({ detail, onRetry }: { detail: string; onRetry: () => void }) {
  return (
    <Banner tone="info" icon="cloudOff" heading="Service unavailable">
      <p className="banner-title">Restaurant catalog is not ready yet.</p>
      <p className="body-sm muted">{detail || "Build it with: python -m src.preprocess"}</p>
      <div className="actions">
        <button type="button" className="btn-secondary" onClick={onRetry}><Icon name="refresh" />Retry</button>
      </div>
    </Banner>
  );
}

