import type { Budget, BudgetOption } from "./types";

export const rupees = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN");
export const count = (n: number) => n.toLocaleString("en-IN");
export const plural = (n: number, word: string) => `${count(n)} ${word}${n === 1 ? "" : "s"}`;

export const capitalize = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s);
export const budgetName = (b: Budget) => capitalize(b);

/** "Medium (₹401–800 for two)" -> "₹401–800" */
export const budgetRange = (label: string) => label.match(/\((.*?)(?: for two)?\)/)?.[1] ?? "";

export function bandFor(cost: number, budgets: BudgetOption[]): Budget | null {
  return budgets.find((b) => cost >= b.min && (b.max == null || cost <= b.max))?.value ?? null;
}

export type RatingTone = "high" | "mid" | "low";
export const ratingTone = (r: number): RatingTone => (r >= 4 ? "high" : r >= 3 ? "mid" : "low");

export const splitList = (s: string) =>
  s.split(",").map((x) => x.trim()).filter(Boolean);

export const cx = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(" ");
