# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Chinese university students, graduate researchers, and engineering teams preparing national innovation proposals (大创), NSFC grant applications, and top-tier conference or journal figures (Nature, IEEE, CVPR, NeurIPS) who need direct manual vector precision alongside zero-API local AI co-working.

## Product Purpose

Provide a local desktop and mobile PWA scientific figure studio (`科研图匠 · SciFigureStudio`) where researchers directly drag, recolor, swap semantically matched components, insert publication-grade vector diagrams, icons, formulas, and charts, co-edit live with local Antigravity AI in a side-by-side split pane, and export 600 DPI PNG and native editable PPTX files without external API keys.

## Positioning

Combines direct WYSIWYG vector editing (canvas-first floating dock ergonomics) with first-class same-type semantic component swapping and zero-API local AI live canvas co-working on real SVG figures.

## Operating Context

Runs locally on Windows (`127.0.0.1` loopback by default, optional `--lan` paired PWA mode for phones on the same Wi-Fi), opens any project folder containing `editable/*.svg`, and outputs publication-ready 600 DPI color and grayscale PNGs and audited native PPTX decks.

## Capabilities and Constraints

- Zero external API keys; all icon packs (211 Lucide + 40 Bioicons), 18 publication templates, 91 shapes, 6 SmartArt presets, 38-type charts with interactive spreadsheet editing, and 9-category math formulas render 100% offline.
- Never mutate user proposal source directories outside explicit project save actions; isolate memory and templates under `SCIFIGURE_MEMORY_DIR` during tests.
- Strict module size limits (Python modules <= 850 lines, JS modules <= 600 lines), zero `!important` and zero bare `z-index` in CSS, zero raw native `<select>` or unstyled browser checkboxes in visible UI.

## Brand Commitments

- Independent brand identity: `科研图匠 · SciFigureStudio`; zero cloned WPS naming or orange badge branding.
- User-confirmed aesthetic direction: Direction A (`极简悬浮画布` — light gallery backdrop, 46px single top bar, floating bottom tool dock, side-by-side AI split pane, optional dark studio shell toggle).
- Publication-grade assets and crafted sub-windows (`U13`/`U14`): clean anchored popovers with zero bottom clipping, 4-tab instant-save Settings modal, and genuine mobile companion ergonomics.

## Product Principles

1. The figure is the hero; tool chrome recedes so the canvas holds >= 68% of the desktop workspace.
2. Single-owner controls with zero toolbar and sidebar duplication.
3. Same-type swap preserves text, position, size, and real visual styling across shapes, textboxes, icons, and 3D assets.
4. AI co-working runs side by side without covering the figure and persists multi-session history locally per figure.
5. One-click 600 DPI PNG and native editable PPTX output stay vector-clean with zero nested `<svg>` defects.
