# Design system — "Sage × Muted Lavender × Cream"

All colours live in `frontend/css/variables.css`. Components and pages use only these variables
(no hard-coded colours in component CSS). Balance target: ~70 % cream/neutral, ~20 % sage, ~10 % lavender.

## Palette
| Token | Hex | Use |
|---|---|---|
| `--bg` | `#FAF7EF` Vanilla Cream | page backgrounds |
| `--bg-secondary` | `#E8EFE8` Pale Sage | secondary sections, panels, table headers, active nav background |
| `--surface` | `#FFFFFF` | cards, panels, sidebar, modals |
| `--sage` | `#B3C4B4` Soft Sage | secondary buttons, hovers, current timeline stage |
| `--sage-dark` | `#657E6C` Deep Sage | primary buttons, active navigation indicator, completed stages, progress, toggles |
| `--lavender` | `#E5DDF0` Muted Lavender | AI-related surfaces only (see below) |
| `--text` | `#343A40` Charcoal | text, headings, chart labels |
| `--text-secondary` | `#73777D` | secondary text |
| `--border` | `#E5E0E8` | dividers, card outlines |
| `--success` / `--warning` / `--error` | `#7EAA8B` / `#D8B47C` / `#C98787` | status dots, fills, borders, timeline problem states |

## Where lavender is used (the ~10 %)
Prompt previews and prompt output (Event Translator, Brand Studio, Asset Library, Approval Center),
the active generation job card, selected candidates, compare panel and manual-import panel (Generation Studio),
the "AI workspace" tag, AI-action buttons (`.btn--ai`: Rebuild prompt, Extract colours, Run evaluation again,
Retry, Regenerate), the Brand DNA scanner beam, info alerts, the secondary chart series, and landing-page
accents for the AI steps. Ordinary statuses use neutral sage badges, not lavender.

## Buttons
`.btn--primary` Deep Sage + white · `.btn--secondary` Soft Sage + charcoal · `.btn--ai` Muted Lavender + charcoal ·
`.btn--outline` white + sage border · `.btn--ghost` text only · `.btn--danger` dark error shade + white.

## Timeline
Completed = Deep Sage (with check) · current = Soft Sage fill with a Deep Sage ring and ripple · upcoming = white
with neutral border · delayed = warning · exception = error. On the public tracking page the header and status title
keep the *customer brand's* colours (brand identity is the purpose of that page); the timeline follows the theme.

## Accessibility decisions
Measured WCAG contrast ratios:

| Pair | Ratio | Result |
|---|---|---|
| Charcoal on cream / white / Soft Sage / lavender | 10.8 / 11.7 / 6.3 / 8.7 | pass AA |
| Secondary text `#73777D` on white | 4.5 | pass AA |
| Secondary text on cream | 4.2 | AA large text only — used for supporting text |
| White on Deep Sage (primary buttons) | 4.42 | passes AA for large text and UI components; 0.08 below AA 4.5 for small text |
| Pastel status colours as text on white | 2.0–2.9 | fail → **not used as text** |

To keep text readable without new hues, darker shades of the same palette hues are used **only for text** and for
the danger button: `--sage-text #566B5C` (5.8:1), `--success-text #476B51` (6.0:1), `--warning-text #835F27` (5.8:1),
`--error-text #A24949` (5.9:1). Tints such as `--lavender-tint` are mixed from palette colours with `color-mix()`
(supported by current Chrome, Edge, Firefox and Safari 16.2+).

**Known compromise:** the exact Deep Sage `#657E6C` was kept for primary buttons as specified. If strict AA for
small button text is required, set `.btn--primary { background: var(--sage-text); }` (5.8:1).

## Not themed on purpose
* Example brand colours (sample brand swatches on the landing page, brand palettes, brand logos, reference art and
  placeholder images drawn in a brand's colours) are customer data, not UI colours.
* The Brand Studio hue histogram colours each bar by the hue it measures.

## Creative components (added with the redesign — palette unchanged)
| Component | File | Notes |
|---|---|---|
| Living Package | `js/components/package-character.js` | box + tape + two eyes; moods `default`, `waiting`, `concerned`; idle blink/bob and hop only when motion is allowed |
| Stage scenes | `js/components/stage-illustrations.js` | one 240×180 SVG per stage; colours come from the brand or the theme; labelled "standard art" when shown to customers |
| Stage list | `js/components/stages.js` | ten stages + fictional sample palettes (mirror of `backend/constants.py`) |
| Image inspector | `js/components/image-viewer.js` | zoom, pan, keyboard, Fullscreen API, focus trap, palette strip |
| Prompt blocks | `css/pages/event-translator.css` | sage left border; warning border past 77 tokens; switched-off blocks fade and strike through |
| Ledger strip | `css/pages/dashboard.css` | numbers in a single band; mono labels |
| Control room | `css/pages/settings.css` | solid sage = connected, dashed lavender = demo/simulated, red dotted + ✕ = broken, grey = not connected |
| Strength guide | `css/pages/auth.css` | four bars; error → warning → sage → sage-dark |

Motion rules: transform/opacity only, 0.2–0.6 s, `power2.out`; motion always shows a real state; nothing
moves under `prefers-reduced-motion`.
| Welcome scene | `js/components/welcome.js` | greeting + road with three stops (real counts) + truck carrying the Living Package; plays once per login (`sessionStorage` flag), Skip/Esc, static under reduced motion |
