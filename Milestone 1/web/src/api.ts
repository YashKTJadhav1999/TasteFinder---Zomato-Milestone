import type { Options, Preferences, RecommendResponse } from "./types";

/** status 0 = network failure; 503 = catalog not built; 500 = server error. */
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

export const isAbort = (e: unknown) => e instanceof DOMException && e.name === "AbortError";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch (e) {
    if (isAbort(e)) throw e;
    throw new ApiError(0, "We couldn’t reach the recommendation service.");
  }
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    /* non-JSON body; handled below */
  }
  if (!res.ok) {
    const detail = (data as { detail?: unknown } | null)?.detail;
    throw new ApiError(res.status, typeof detail === "string" ? detail : "Something went wrong. Please try again.");
  }
  return data as T;
}

export const getOptions = (signal?: AbortSignal) => request<Options>("/api/options", { signal });

export const getRecommendations = (prefs: Preferences, signal?: AbortSignal) =>
  request<RecommendResponse>("/api/recommend", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(prefs),
    signal,
  });
