import { useCallback, useEffect, useId, useRef, useState } from "react";
import { AppBar, Footer, Hero, SummaryBar } from "./components/Layout";
import { PreferencesForm } from "./components/PreferencesForm";
import {
  EmptyState, ErrorState, InitialState, LoadingState, ResultsState, UnavailableState, type Example,
} from "./components/ResultStates";
import { useToast } from "./components/Toasts";
import { useOptions } from "./hooks/useOptions";
import { useRecommendations } from "./hooks/useRecommendations";
import type { Options, Preferences } from "./types";

const defaultsFrom = (o: Options): Preferences => ({
  location: "",
  budget: o.defaults.budget,
  cuisine: o.defaults.cuisine,
  min_rating: o.defaults.min_rating,
  limit: o.defaults.limit,
  additional_preferences: "",
});

/** Match an example's "BTM" against the real catalog values; "" if absent. */
function pick(list: string[], wanted?: string) {
  if (!wanted) return "";
  const w = wanted.toLowerCase();
  return list.find((x) => x.toLowerCase() === w) ?? list.find((x) => x.toLowerCase().startsWith(w)) ?? "";
}

const isNarrow = () => window.matchMedia("(max-width: 1023.98px)").matches;

export default function App() {
  const { state: opts, reload } = useOptions();
  const [howOpen, setHowOpen] = useState(false);
  const howId = useId();

  return (
    <>
      <AppBar howOpen={howOpen} onToggleHow={() => setHowOpen((o) => !o)} howId={howId} />
      <main className="container main">
        <Hero howOpen={howOpen} howId={howId} />
        {opts.status === "ready" ? (
          <Finder options={opts.options} />
        ) : (
          <div className="layout single">
            {opts.status === "loading" && <LoadingState />}
            {opts.status === "unavailable" && <UnavailableState detail={opts.detail} onRetry={reload} />}
            {opts.status === "error" && <ErrorState title="Can’t reach the server." detail={opts.detail} onRetry={reload} />}
          </div>
        )}
      </main>
      <Footer />
    </>
  );
}

function Finder({ options }: { options: Options }) {
  const toast = useToast();
  const { state, search, reset } = useRecommendations();
  const [draft, setDraft] = useState<Preferences>(() => defaultsFrom(options));
  const [collapsed, setCollapsed] = useState(false);
  const panelRef = useRef<HTMLElement>(null);
  const resultsRef = useRef<HTMLElement>(null);
  const busy = state.kind === "loading";
  const errors = state.kind === "invalid" ? state.errors : {};

  const run = useCallback(
    (query: Preferences) => {
      setDraft(query);
      setCollapsed(true);
      search(query);
      if (isNarrow()) resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    },
    [search],
  );

  // Field errors re-open the form and surface a toast.
  useEffect(() => {
    if (state.kind === "invalid") {
      setCollapsed(false);
      toast("error", "Please fix the highlighted fields.");
    }
  }, [state, toast]);

  const patchAndRun = (patch: Partial<Preferences>) => {
    if (busy || !("query" in state)) return;
    run({ ...state.query, ...patch });
  };

  const runExample = (ex: Example) => {
    run({
      ...defaultsFrom(options),
      ...ex.patch,
      location: pick(options.locations, ex.patch.location),
      cuisine: pick(options.cuisines, ex.patch.cuisine),
    });
  };

  const editForm = () => {
    setCollapsed(false);
    requestAnimationFrame(() => {
      panelRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      document.getElementById("location")?.focus({ preventScroll: true });
    });
  };

  const onReset = () => {
    setDraft(defaultsFrom(options));
    reset();
  };

  const showSummary = collapsed && state.kind !== "idle" && state.kind !== "invalid";

  return (
    <>
      {showSummary && "query" in state && <SummaryBar query={state.query} options={options} onEdit={editForm} />}
      <div className="layout">
        <aside ref={panelRef} className={showSummary ? "prefs-panel collapsed" : "prefs-panel"}>
          <PreferencesForm
            options={options}
            value={draft}
            onChange={setDraft}
            onSubmit={() => run(draft)}
            onReset={onReset}
            errors={errors}
            busy={busy}
          />
        </aside>

        <section ref={resultsRef} className="results" aria-live="polite" aria-label="Recommendations">
          {(state.kind === "idle" || state.kind === "invalid") && <InitialState onExample={runExample} disabled={busy} />}
          {state.kind === "loading" && <LoadingState />}
          {state.kind === "results" && (
            <ResultsState resp={state.resp} query={state.query} options={options} onPatch={patchAndRun} onEdit={editForm} />
          )}
          {state.kind === "empty" && (
            <EmptyState query={state.query} message={state.message} options={options} onPatch={patchAndRun} onEdit={editForm} />
          )}
          {state.kind === "error" && <ErrorState title={state.title} detail={state.detail} onRetry={() => run(state.query)} />}
          {state.kind === "unavailable" && <UnavailableState detail={state.detail} onRetry={() => run(state.query)} />}
        </section>
      </div>
    </>
  );
}
