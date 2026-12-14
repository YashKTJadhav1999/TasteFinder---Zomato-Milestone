import type { CSSProperties, ReactNode } from "react";
import { budgetName, budgetRange, cx, ratingTone } from "../format";
import type { Budget, BudgetOption } from "../types";
import { Icon } from "./Icon";

/** Label row + control + inline error, shared by every form field. */
export function Field({
  label, htmlFor, aside, error, errorId, children, as = "div", className,
}: {
  label: ReactNode;
  htmlFor?: string;
  aside?: ReactNode;
  error?: string;
  errorId: string;
  children: ReactNode;
  as?: "div" | "fieldset";
  className?: string;
}) {
  const Tag = as;
  const labelNode = as === "fieldset"
    ? <legend className="label-md">{label}</legend>
    : <label htmlFor={htmlFor} className="label-md">{label}</label>;
  return (
    <Tag className={cx("field", error && "invalid", className)}>
      {aside ? <div className="field-head">{labelNode}{aside}</div> : labelNode}
      {children}
      {error && <small id={errorId} className="err">{error}</small>}
    </Tag>
  );
}

export function BudgetSegmented({
  value, options, onChange, describedBy,
}: { value: Budget; options: BudgetOption[]; onChange: (b: Budget) => void; describedBy?: string }) {
  return (
    <div className="segmented" role="radiogroup" aria-label="Budget for two" aria-describedby={describedBy}>
      {options.map((b) => (
        <label key={b.value}>
          <input type="radio" name="budget" value={b.value} checked={value === b.value} onChange={() => onChange(b.value)} />
          <span className="seg">
            <span className="label-md">{budgetName(b.value)}</span>
            <span className="label-sm num">{budgetRange(b.label)}</span>
          </span>
        </label>
      ))}
    </div>
  );
}

export function RatingPill({ value, size = "md" }: { value: number; size?: "md" | "sm" }) {
  return (
    <span className={cx("rating-pill", ratingTone(value), size === "sm" && "sm")}>
      <Icon name="star" size="sm" />
      <span>{value.toFixed(1)}</span>
    </span>
  );
}

export function RatingSlider({
  id, value, min, max, onChange, describedBy,
}: { id: string; value: number; min: number; max: number; onChange: (v: number) => void; describedBy?: string }) {
  const fill = ((value - min) / (max - min)) * 100;
  return (
    <>
      <input
        id={id}
        type="range"
        className="slider"
        min={min}
        max={max}
        step={0.1}
        value={value}
        aria-valuetext={`${value.toFixed(1)} stars or more`}
        aria-describedby={describedBy}
        style={{ "--fill": `${fill}%` } as CSSProperties}
        onChange={(e) => onChange(Number(e.target.value))}
      />
      <div className="slider-scale label-sm muted">
        <span>{min.toFixed(1)}</span>
        <span>{((min + max) / 2).toFixed(1)}</span>
        <span>{max.toFixed(1)}</span>
      </div>
    </>
  );
}

export function Stepper({
  value, min, max, onChange, labelledBy,
}: { value: number; min: number; max: number; onChange: (v: number) => void; labelledBy: string }) {
  return (
    <div className="stepper" role="group" aria-labelledby={labelledBy}>
      <button type="button" className="icon-btn" aria-label="Decrease results" disabled={value <= min} onClick={() => onChange(value - 1)}>
        <Icon name="minus" />
      </button>
      <output className="label-lg num" aria-live="polite">{value}</output>
      <button type="button" className="icon-btn" aria-label="Increase results" disabled={value >= max} onClick={() => onChange(value + 1)}>
        <Icon name="plus" />
      </button>
    </div>
  );
}

export function ToggleChip({ pressed, onClick, children }: { pressed: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" className="chip" aria-pressed={pressed} onClick={onClick}>
      <Icon name="check" size="sm" />
      {children}
    </button>
  );
}
