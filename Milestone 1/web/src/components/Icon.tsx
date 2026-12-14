import type { ReactNode } from "react";

const PATHS = {
  restaurant: <path d="M8 2v9a2 2 0 0 1-2 2v9M4 2v6a2 2 0 0 0 4 0V2M6 2v6M17 22V2c-2.5 1-4 4-4 8v4h4" />,
  sparkle: <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z" />,
  pin: <><path d="M12 21s-7-6.2-7-12a7 7 0 0 1 14 0c0 5.8-7 12-7 12z" /><circle cx="12" cy="9" r="2.5" /></>,
  chevron: <path d="M6 9l6 6 6-6" />,
  star: <path className="fill" d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z" />,
  minus: <path d="M5 12h14" />,
  plus: <path d="M12 5v14M5 12h14" />,
  check: <path d="M5 12l5 5 9-10" />,
  close: <path d="M6 6l12 12M18 6L6 18" />,
  bag: <path d="M5 8h14l-1 13H6zM9 8V6a3 3 0 0 1 6 0v2" />,
  calendar: <><rect x="4" y="5" width="16" height="16" rx="2" /><path d="M4 10h16M9 3v4M15 3v4M9 15l2 2 4-4" /></>,
  warning: <path d="M12 3l10 18H2zM12 10v5M12 18v.01" />,
  error: <><circle cx="12" cy="12" r="9" /><path d="M12 7v6M12 16v.01" /></>,
  cloudOff: <path d="M3 3l18 18M8 8a5 5 0 0 0-1 9.9h10M12 6a6 6 0 0 1 6 6 4 4 0 0 1 2 5" />,
  refresh: <path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5" />,
  bolt: <path d="M13 2L4 14h7l-1 8 9-12h-7z" />,
  group: <><circle cx="9" cy="8" r="3" /><circle cx="17" cy="9" r="2.5" /><path d="M3 20a6 6 0 0 1 12 0M15 20a4.5 4.5 0 0 1 6.5-4" /></>,
  plate: <><circle cx="12" cy="12" r="8" /><circle cx="12" cy="12" r="4" /></>,
  search: <><circle cx="11" cy="11" r="6.5" /><path d="M16 16l4.5 4.5" /></>,
} satisfies Record<string, ReactNode>;

export type IconName = keyof typeof PATHS;
type Size = "sm" | "md" | "lg";

export function Icon({ name, size = "md", className }: { name: IconName; size?: Size; className?: string }) {
  return (
    <svg
      className={["icon", size !== "md" && size, className].filter(Boolean).join(" ")}
      viewBox="0 0 24 24"
      aria-hidden="true"
      focusable="false"
    >
      {PATHS[name]}
    </svg>
  );
}
