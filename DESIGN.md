# Design System — SciFigureStudio v3.0 (Swiss-Neutral Editorial Studio)

## Visual World

Mode: **Operate** (precision vector creation tool).
Reference craft bar: **Figma / Apple Keynote / Linear** light studio chrome paired with **Nature / IEEE / CVPR** publication restraint on the canvas.

## Color Tokens

- `--bg`: `#ECEEF1` (cool-neutral gallery backdrop so white paper figures separate cleanly)
- `--chrome`: `#FFFFFF` (primary toolbars, inspector, modals)
- `--panel`: `#FAFAFB` (secondary rail surface, subtle 1-step luminance shift)
- `--inset`: `#F2F3F5` (segmented control tracks, compact inputs)
- `--hover`: `#ECEEF2` (quiet neutral hover)
- `--line`: `rgba(15, 23, 42, 0.08)` (1px etched hairlines)
- `--line-strong`: `rgba(15, 23, 42, 0.15)` (control outlines & active borders)
- `--ink`: `#111318` (primary text & active icons, >= 15:1 on white)
- `--ink-2`: `#424956` (secondary labels & metadata, >= 8.2:1 on white)
- `--ink-3`: `#565e6d` (muted hints & units, >= 5.8:1 on inset and >= 6.6:1 on white)
- `--accent`: `#18181B` (charcoal monochrome primary CTA & active tab pill; `#FFFFFF` text >= 17:1)
- `--accent-hover`: `#2E2E34`
- `--sel-blue`: `#2563EB` (reserved exclusively for canvas selection bounds, alignment guides, and active color rings)
- `--ai`: `#0F766E` / `--ai-bg`: `#F0FAF8` / `--ai-bd`: `rgba(15, 118, 110, 0.25)` (quiet teal semantic channel for AI co-working)

## Structural Discipline

- Zero nested box-inside-box cards in the right inspector: sections separate with single `1px` hairlines (`border-bottom: 1px solid var(--line)`).
- Compact horizontal palette strips (5-color continuous bar + journal name) replace chunky 3-square cards.
- Every UI icon and library icon comes from real MIT/Apache/CC0 designer vector libraries (Lucide, IBM Carbon, Bioicons) with uniform `1.5px` stroke weight for linear icons.
- Every template card renders a true WYSIWYG SVG thumbnail directly from its real multi-component definition.
