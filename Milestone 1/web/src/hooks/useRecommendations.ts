import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getRecommendations, isAbort } from "../api";
import type { FieldName, Preferences, RecommendResponse } from "../types";

export type ResultState =
  | { kind: "idle" }
  | { kind: "loading"; query: Preferences }
  | { kind: "results"; query: Preferences; resp: RecommendResponse }
  | { kind: "empty"; query: Preferences; message: string }
  | { kind: "invalid"; query: Preferences; errors: Partial<Record<FieldName, string>> }
  | { kind: "error"; query: Preferences; title: string; detail: string }
  | { kind: "unavailable"; query: Preferences; detail: string };

const GENERIC = "Something went wrong. Please try again.";

/** One request at a time (edge case U-02): `search` is ignored while a request is in flight. */
export function useRecommendations() {
  const [state, setState] = useState<ResultState>({ kind: "idle" });
  const inFlight = useRef(false);
  const ctrl = useRef<AbortController | null>(null);

  useEffect(() => () => ctrl.current?.abort(), []);

  const search = useCallback(async (query: Preferences) => {
    if (inFlight.current) return false;
    inFlight.current = true;
    const c = (ctrl.current = new AbortController());
    setState({ kind: "loading", query });
    try {
      const resp = await getRecommendations(query, c.signal);
      if (resp.errors && Object.keys(resp.errors).length) setState({ kind: "invalid", query, errors: resp.errors });
      else if (!resp.recommendations.length) setState({ kind: "empty", query, message: resp.message });
      else setState({ kind: "results", query, resp });
    } catch (e) {
      if (isAbort(e)) return false;
      if (e instanceof ApiError && e.status === 503) setState({ kind: "unavailable", query, detail: e.message });
      else if (e instanceof ApiError && e.status === 0)
        setState({ kind: "error", query, title: GENERIC, detail: "We couldn’t reach the recommendation service. Your preferences are preserved." });
      else {
        const msg = (e as Error).message;
        setState({ kind: "error", query, title: GENERIC, detail: msg && msg !== GENERIC ? msg : "Your preferences are preserved." });
      }
    } finally {
      inFlight.current = false;
    }
    return true;
  }, []);

  const reset = useCallback(() => setState({ kind: "idle" }), []);

  return { state, search, reset };
}
