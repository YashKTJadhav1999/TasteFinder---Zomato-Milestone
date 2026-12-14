Design a dark-theme, component-based web app UI for an AI-powered restaurant recommender for Bangalore. The user fills a short preferences form, and an LLM returns ranked restaurants, each with a short "why this fits" explanation. Desktop-first (1440px), responsive down to 375px mobile. Build it from reusable components with consistent design tokens.

APP NAME & TONE
- Working name: "TasteFinder" (placeholder; original brand, do not imitate Zomato or Swiggy).
- Tone: warm, modern, confident. Feels like a premium food app at night: deep charcoal surfaces, one warm accent color, clean typography.

DESIGN TOKENS (dark theme)
- Background: #0E0F12 (page), #16181D (surface/card), #1E2128 (raised/hover), #2A2E37 (borders/dividers)
- Text: #F2F3F5 (primary), #A3A8B3 (secondary), #6B7180 (muted/placeholder)
- Accent: warm coral #FF6B4A (primary buttons, focus rings, active states), accent hover #FF8266
- Rating colors: green #3DD68C (4.0+), amber #F5B83D (3.0–3.9), red #F2555A (below 3.0)
- Status: info #5B9DFF, warning #F5B83D, error #F2555A
- Typography: Inter (or similar geometric sans). H1 32/40 semibold, H2 22/30 semibold, body 15/24, small 13/20, numbers in tabular figures.
- Radius: 12px cards, 8px inputs/buttons, 999px chips/pills
- Spacing: 4px base grid (8, 12, 16, 24, 32, 48)
- Elevation: subtle 1px borders plus soft shadows. No heavy glows. Focus ring: 2px accent outline with offset.
- Meets WCAG AA contrast on all text.

PAGE LAYOUT (single page)
1. Top App Bar: logo mark + app name on the left; small "Powered by AI" pill and a "How it works" text link on the right.
2. Hero strip: headline "Find your next great meal in Bangalore", one-line subtext "Tell us what you're craving. AI ranks the best matches and explains why."
3. Two-column body on desktop:
   - Left (≈380px, sticky): Preferences Panel (form)
   - Right (fluid): Results Area
   On mobile: form on top, collapsible after submit into a compact "Edit preferences" summary bar.

COMPONENTS (design each as a reusable component with its states)

1. Preferences Panel (card containing the form)
   - Location: searchable Select/Combobox. First option "Anywhere in Bangalore", then about 93 neighborhoods (e.g., Indiranagar, Koramangala 5th Block, Banashankari, BTM, HSR, Whitefield, Jayanagar).
   - Budget: Segmented Control with 3 options, each showing a label and a sublabel:
     Low (₹0–400 for two), Medium (₹401–800 for two, default selected), High (₹801+ for two)
   - Cuisine (optional): searchable Select, default "All cuisines" (e.g., North Indian, Chinese, South Indian, Italian, Cafe, Biryani, Desserts).
   - Minimum rating: Slider 0.0–5.0, step 0.1, default 3.5, with the live value shown in a star badge.
   - Number of results: Stepper or small slider 1–10, default 5.
   - Additional preferences: Textarea with placeholder "e.g., family-friendly, quick service, rooftop, good for groups" and a character counter (max ~300). Optional quick-add Chips below it: "Family-friendly", "Quick service", "Romantic", "Outdoor seating", "Pet-friendly".
   - Primary Button: "Get recommendations" (full width). States: default, hover, pressed, loading (spinner + "Finding matches…"), disabled.
   - Secondary text button: "Reset".
   - Inline field error state: red border + helper text under the field.

2. AI Summary Banner (top of results)
   - Small sparkle icon, label "AI summary", 1–2 sentence summary from the model.
   - Meta row: "Ranked 5 of 15 candidates · 128 restaurants matched your filters".
   - Variant: "Fallback" notice (amber) when AI was unavailable: "AI ranking unavailable. Showing top matches by rating and popularity."

3. Restaurant Recommendation Card (the core component)
   - Rank badge (#1, #2…) top-left; the #1 card gets a subtle accent border and a "Top pick" tag.
   - Restaurant name (H2), neighborhood with a map-pin icon.
   - Rating pill (star + 4.3, color-coded) and vote count (e.g., "1,240 votes").
   - Cuisine chips (e.g., "North Indian", "Chinese", "Biryani"), max 3 + "+2".
   - Cost: "₹600 for two" with a budget band tag.
   - Feature icons: "Online order", "Table booking" (shown only when true).
   - "Why it fits" block: slightly raised inner panel with an accent left border holding the AI explanation (2–4 lines, expandable "Read more").
   - Card states: default, hover (raised bg + border brighten), focused.
   - Compact variant for mobile (stacked layout).

4. Results Header / Toolbar
   - "Top 5 recommendations" title + applied-filter chips (Indiranagar · Medium · Italian · 3.5★+), each removable, and an "Edit" link.

5. Skeleton Loader
   - 3 shimmering placeholder cards matching the Recommendation Card layout, plus a placeholder summary banner.

6. Empty State
   - Illustration-free: large muted icon (plate/fork), title "No restaurants match these filters", helper text, and suggestion chips: "Lower minimum rating to 3.0", "Try Anywhere in Bangalore", "Switch to All cuisines".

7. Initial (pre-search) State
   - Friendly prompt card: "Set your preferences and hit Get recommendations", plus 3 example query chips: "Cheap biryani in BTM", "Date night in Indiranagar", "Family dinner in Jayanagar".

8. Error State / Toast
   - Inline error card (red accent) "Something went wrong. Please try again." with a Retry button.
   - Toast component for transient messages (top-right desktop, bottom on mobile).
   - Service-unavailable variant: "Restaurant catalog is not ready yet."

9. Base primitives (show in a component sheet)
   - Button (primary, secondary, ghost, icon), Input, Textarea, Select/Combobox with search, Segmented Control, Slider, Chip (default, selected, removable), Badge/Pill, Rating Pill, Tooltip, Card, Divider, Spinner, Toast.

10. Footer
   - Small muted text: "Data: Zomato Bangalore dataset (Hugging Face) · Recommendations generated by an LLM and may be imperfect."

SCREENS TO GENERATE
1. Desktop: initial state (empty form, pre-search prompt)
2. Desktop: loading state (skeletons)
3. Desktop: results state with summary banner and 5 recommendation cards (use realistic Bangalore sample data)
4. Desktop: empty state (no matches)
5. Desktop: error/fallback state
6. Mobile: form screen and results screen
7. Component sheet showing all components and their states on the dark background

INTERACTION NOTES
- Changing form fields never auto-submits; only the "Get recommendations" button triggers a search.
- Smooth 150–200ms transitions on hover/focus; cards fade/slide in on results load.
- All controls keyboard-accessible with visible focus rings.
- Currency always formatted as ₹ with thousands separators (₹1,200).
