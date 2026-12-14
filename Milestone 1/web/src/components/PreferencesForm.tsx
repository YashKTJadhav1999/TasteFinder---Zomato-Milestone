import { useMemo, type FormEvent } from "react";
import { splitList } from "../format";
import type { FieldName, Options, Preferences } from "../types";
import { Combobox } from "./Combobox";
import { BudgetSegmented, Field, RatingPill, RatingSlider, Stepper, ToggleChip } from "./Controls";
import { useToast } from "./Toasts";

export const QUICK_PREFS = ["Family-friendly", "Quick service", "Romantic", "Outdoor seating", "Pet-friendly"];

interface Props {
  options: Options;
  value: Preferences;
  onChange: (next: Preferences) => void;
  onSubmit: () => void;
  onReset: () => void;
  errors: Partial<Record<FieldName, string>>;
  busy: boolean;
}

const errId = (f: FieldName) => `err-${f}`;

export function PreferencesForm({ options, value, onChange, onSubmit, onReset, errors, busy }: Props) {
  const toast = useToast();
  const set = <K extends FieldName>(key: K, v: Preferences[K]) => onChange({ ...value, [key]: v });
  const described = (f: FieldName) => (errors[f] ? errId(f) : undefined);

  const locationOptions = useMemo(
    () => [{ value: "", label: options.anywhere_label }, ...options.locations.map((l) => ({ value: l, label: l }))],
    [options],
  );
  const cuisineOptions = useMemo(
    () => [{ value: "", label: options.all_cuisines_label }, ...options.cuisines.map((c) => ({ value: c, label: c }))],
    [options],
  );

  const extras = splitList(value.additional_preferences).map((s) => s.toLowerCase());
  const maxChars = options.limits.max_preference_chars;

  const toggleQuick = (pref: string) => {
    const parts = splitList(value.additional_preferences);
    const i = parts.findIndex((p) => p.toLowerCase() === pref.toLowerCase());
    if (i >= 0) parts.splice(i, 1);
    else parts.push(pref);
    const next = parts.join(", ");
    if (next.length > maxChars) {
      toast("warn", "That would go over the character limit.");
      return;
    }
    set("additional_preferences", next);
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!busy) onSubmit();
  };

  return (
    <form className="card card-elevated form" onSubmit={submit} noValidate aria-label="Preferences">
      <div className="form-head">
        <h2>Preferences</h2>
        <button type="button" className="btn-text" onClick={onReset}>Reset</button>
      </div>

      <Field label="Location" htmlFor="location" error={errors.location} errorId={errId("location")}>
        <Combobox
          id="location"
          icon="pin"
          value={value.location}
          options={locationOptions}
          onChange={(v) => set("location", v)}
          invalid={!!errors.location}
          describedBy={described("location")}
          searchPlaceholder="Search neighborhoods"
        />
      </Field>

      <Field as="fieldset" label="Budget for two" error={errors.budget} errorId={errId("budget")}>
        <BudgetSegmented value={value.budget} options={options.budgets} onChange={(b) => set("budget", b)} describedBy={described("budget")} />
      </Field>

      <Field
        label="Cuisine"
        htmlFor="cuisine"
        aside={<span className="label-sm muted">Optional</span>}
        error={errors.cuisine}
        errorId={errId("cuisine")}
      >
        <Combobox
          id="cuisine"
          icon="restaurant"
          value={value.cuisine}
          options={cuisineOptions}
          onChange={(v) => set("cuisine", v)}
          invalid={!!errors.cuisine}
          describedBy={described("cuisine")}
          searchPlaceholder={`Search ${options.cuisines.length} cuisines`}
        />
      </Field>

      <Field
        label="Minimum rating"
        htmlFor="min_rating"
        aside={<RatingPill value={value.min_rating} />}
        error={errors.min_rating}
        errorId={errId("min_rating")}
      >
        <RatingSlider
          id="min_rating"
          value={value.min_rating}
          min={options.limits.rating_min}
          max={options.limits.rating_max}
          onChange={(v) => set("min_rating", v)}
          describedBy={described("min_rating")}
        />
      </Field>

      <div className="field">
        <div className="field-row">
          <div>
            <span className="label-md block" id="limit-label">Number of results</span>
            <span className="body-sm muted block">Between 1 and {options.limits.max_results}</span>
          </div>
          <Stepper
            value={value.limit}
            min={1}
            max={options.limits.max_results}
            onChange={(v) => set("limit", v)}
            labelledBy="limit-label"
          />
        </div>
        {errors.limit && <small className="err">{errors.limit}</small>}
      </div>

      <Field
        label="Additional preferences"
        htmlFor="additional_preferences"
        aside={<span className="label-sm muted num">{value.additional_preferences.length}/{maxChars}</span>}
        error={errors.additional_preferences}
        errorId={errId("additional_preferences")}
      >
        <textarea
          id="additional_preferences"
          rows={3}
          maxLength={maxChars}
          placeholder="e.g., family-friendly, quick service, rooftop, good for groups"
          value={value.additional_preferences}
          aria-describedby={described("additional_preferences")}
          onChange={(e) => set("additional_preferences", e.target.value)}
        />
        <div className="chips" aria-label="Quick add">
          {QUICK_PREFS.map((p) => (
            <ToggleChip key={p} pressed={extras.includes(p.toLowerCase())} onClick={() => toggleQuick(p)}>
              {p}
            </ToggleChip>
          ))}
        </div>
      </Field>

      <button type="submit" className="btn-primary block" disabled={busy} aria-busy={busy}>
        {busy && <span className="spinner" aria-hidden="true" />}
        <span>{busy ? "Finding matches…" : "Get recommendations"}</span>
      </button>
    </form>
  );
}
