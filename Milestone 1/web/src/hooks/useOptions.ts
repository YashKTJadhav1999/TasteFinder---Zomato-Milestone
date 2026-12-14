import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getOptions, isAbort } from "../api";
import type { Options } from "../types";

export type OptionsState =
  | { status: "loading" }
  | { status: "ready"; options: Options }
  | { status: "unavailable"; detail: string } // 503: catalog not built
  | { status: "error"; detail: string };

export function useOptions() {
  const [state, setState] = useState<OptionsState>({ status: "loading" });
  const ctrl = useRef<AbortController | null>(null);

  const load = useCallback(async () => {
    ctrl.current?.abort();
    const c = (ctrl.current = new AbortController());
    setState({ status: "loading" });
    try {
      setState({ status: "ready", options: await getOptions(c.signal) });
    } catch (e) {
      if (isAbort(e)) return;
      if (e instanceof ApiError && e.status === 503) setState({ status: "unavailable", detail: e.message });
      else setState({
        status: "error",
        detail: e instanceof ApiError && e.status === 0 ? "Is the API running? Start it with: python -m src.api" : String((e as Error).message),
      });
    }
  }, []);

  useEffect(() => {
    load();
    return () => ctrl.current?.abort();
  }, [load]);

  return { state, reload: load };
}
