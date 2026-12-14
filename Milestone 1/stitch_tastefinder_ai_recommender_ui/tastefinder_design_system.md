---
name: "TasteFinder — Nighttime Culinary Discovery"
description: "A warm, modern, confident dark-theme design system for TasteFinder, an AI-powered Bangalore restaurant recommender."
---

## Overview

TasteFinder is an AI-powered restaurant recommender for Bangalore. The visual language feels like a premium food app at night: deep charcoal surfaces (`#0E0F12` to `#1E2128`), crisp 1px borders (`#2A2E37`), one warm coral accent (`#FF6B4A`), and clean geometric typography (`Inter`) with tabular figures for prices, ratings, and vote counts.

The tone is warm, modern, and confident—never cluttered or neon. Color is used with restraint: coral marks primary actions, focus rings, and the #1 top pick, while semantic green, amber, and red are reserved strictly for ratings and system states.

## Colors

Deep charcoal layers establish hierarchy without heavy drop shadows. Text and interactive elements meet WCAG AA contrast against their surfaces.

- **Page & Surfaces:** `#0E0F12` forms the canvas; `#16181D` holds cards and panels; `#1E2128` marks raised inner panels, hover states, and active inputs; `#2A2E37` provides 1px borders and dividers.
- **Accent:** Warm coral (`#FF6B4A`, hover `#FF8266`) drives primary buttons, focus rings, and active filter states, paired with dark `#0E0F12` label text for high contrast.
- **Ratings & Status:** Green (`#3DD68C`) for 4.0+ ratings, amber (`#F5B83D`) for 3.0–3.9 ratings and fallback notices, red (`#F2555A`) for below 3.0 ratings and errors, and info blue (`#5B9DFF`) for informational accents.

```yaml
colors:
  page: "#0E0F12"
  surface: "#16181D"
  surface-raised: "#1E2128"
  border: "#2A2E37"
  text-primary: "#F2F3F5"
  text-secondary: "#A3A8B3"
  text-muted: "#6B7180"
  accent: "#FF6B4A"
  accent-hover: "#FF8266"
  on-accent: "#0E0F12"
  accent-surface: "#2B1815"
  rating-high: "#3DD68C"
  rating-mid: "#F5B83D"
  rating-low: "#F2555A"
  info: "#5B9DFF"
  warning: "#F5B83D"
  error: "#F2555A"
  warning-surface: "#261E10"
  error-surface: "#281417"
  info-surface: "#131E2E"
  success-surface: "#11241B"
```

## Typography

**Inter** is used across all roles for clean legibility on dark surfaces. All numeric values—ratings, vote counts, character counters, and ₹ prices with thousands separators—use `tabular-nums`.

```yaml
typography:
  headline-lg:
    fontFamily: "Inter"
    fontSize: 32px
    fontWeight: 600
    lineHeight: 40px
    letterSpacing: -0.5px
  headline-lg-mobile:
    fontFamily: "Inter"
    fontSize: 26px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Inter"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.2px
  body-md:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
  body-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
  label-lg:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
  label-md:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 20px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
```

## Layout & Spacing

Desktop-first (1440px max container width) with a two-column body: a sticky 380px Preferences Panel on the left and a fluid Results Area on the right, separated by 32px gutters. Responsive down to 375px mobile, where the layout collapses to a single column and the submitted form condenses into a compact "Edit preferences" summary bar. Built on a strict 4px base grid (8, 12, 16, 24, 32, 48).

```yaml
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 24px
  2xl: 32px
  3xl: 48px
```

## Elevation & Depth

Hierarchy relies on tonal surface stepping (`#0E0F12` → `#16181D` → `#1E2128`) paired with subtle 1px `#2A2E37` borders and soft ambient shadows (`0 8px 24px rgba(0, 0, 0, 0.35)`). Never use heavy neon glows or backdrop blur. Interactive focus uses a crisp 2px `#FF6B4A` outline with a 2px offset.

## Shapes

Consistent corner radii: 12px for cards and major panels, 8px for inputs, selects, segmented controls, and buttons, and 999px for chips, pills, and badges.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 8px
  lg: 12px
  full: 999px
```

## Motion & Micro-interaction

Smooth 150–200ms transitions on hover, focus, and state changes. Result cards fade and slide in subtly on load. Honor `prefers-reduced-motion` and animate only `transform`, `opacity`, and `color`/`border-color`.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: ease-out
  card-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Tone:** Warm, modern, confident, and direct. No filler or buzzwords.
- **Capitalisation:** Sentence case for headings, buttons, and labels.
- **Terminology:** "Preferences" (form), "Recommendations" (results), "Why it fits" (AI explanation).
- **Formatting:** Currency always formatted as `₹` with thousands separators (e.g., `₹1,200 for two`). Ratings shown to 1 decimal place (`4.3`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Chip** → `@components/chip.html` — `chip-action`, `chip-input`, `chip-with-icon`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Select** → `@components/select.html` — `select-native`, `select-custom`
- **Skeleton** → `@components/skeleton.html` — `skeleton-text`, `skeleton-card`
- **Toast** → `@components/toast.html` — `toast-success`
