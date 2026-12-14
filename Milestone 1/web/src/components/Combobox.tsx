import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { cx } from "../format";
import { Icon, type IconName } from "./Icon";

export interface ComboOption { value: string; label: string }

interface Props {
  id: string;
  value: string;
  options: ComboOption[];
  onChange: (value: string) => void;
  icon: IconName;
  invalid?: boolean;
  describedBy?: string;
  searchPlaceholder?: string;
}

/** Searchable single-select. A button opens a popover with a filter box and a listbox
 *  (ARIA combobox pattern): arrows move, Enter picks, Escape closes. */
export function Combobox({ id, value, options, onChange, icon, invalid, describedBy, searchPlaceholder = "Search…" }: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const listId = useId();

  const selected = options.find((o) => o.value === value) ?? options[0];
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? options.filter((o) => o.label.toLowerCase().includes(q)) : options;
  }, [options, query]);

  // Reset the filter and highlight the current value each time the popover opens.
  useEffect(() => {
    if (!open) return;
    setQuery("");
    setActive(Math.max(0, options.findIndex((o) => o.value === value)));
    inputRef.current?.focus();
    const onDown = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, [open]); // runs on open/close only; value/options are read at that moment

  useEffect(() => {
    if (open) listRef.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active, open, filtered]);

  const close = (refocus = true) => {
    setOpen(false);
    if (refocus) triggerRef.current?.focus();
  };
  const choose = (o: ComboOption) => {
    onChange(o.value);
    close();
  };

  const onInputKey = (e: KeyboardEvent<HTMLInputElement>) => {
    switch (e.key) {
      case "ArrowDown":
        e.preventDefault();
        setActive((a) => Math.min(filtered.length - 1, a + 1));
        break;
      case "ArrowUp":
        e.preventDefault();
        setActive((a) => Math.max(0, a - 1));
        break;
      case "Home":
        e.preventDefault();
        setActive(0);
        break;
      case "End":
        e.preventDefault();
        setActive(filtered.length - 1);
        break;
      case "Enter":
        e.preventDefault();
        if (filtered[active]) choose(filtered[active]);
        break;
      case "Escape":
        e.preventDefault();
        close();
        break;
      case "Tab":
        close(false);
        break;
    }
  };

  const optId = (i: number) => `${listId}-opt-${i}`;

  return (
    <div className="combo" ref={rootRef}>
      <button
        id={id}
        ref={triggerRef}
        type="button"
        className={cx("combo-trigger", invalid && "invalid", open && "open")}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-describedby={describedBy}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            setOpen(true);
          }
        }}
      >
        <Icon name={icon} className="accent" />
        <span className="combo-value">{selected?.label}</span>
        <Icon name="chevron" className="combo-chevron" />
      </button>

      {open && (
        <div className="combo-pop">
          <div className="combo-search">
            <Icon name="search" size="sm" />
            <input
              ref={inputRef}
              role="combobox"
              aria-expanded="true"
              aria-controls={listId}
              aria-autocomplete="list"
              aria-activedescendant={filtered[active] ? optId(active) : undefined}
              aria-label={searchPlaceholder}
              placeholder={searchPlaceholder}
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setActive(0);
              }}
              onKeyDown={onInputKey}
            />
          </div>
          <ul id={listId} ref={listRef} role="listbox" className="combo-list">
            {filtered.length === 0 && <li className="combo-empty">No matches</li>}
            {filtered.map((o, i) => (
              <li
                key={o.value || "__all"}
                id={optId(i)}
                role="option"
                aria-selected={o.value === value}
                data-index={i}
                className={cx("combo-option", i === active && "active", o.value === value && "selected")}
                onMouseEnter={() => setActive(i)}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => choose(o)}
              >
                <span>{o.label}</span>
                {o.value === value && <Icon name="check" size="sm" />}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
