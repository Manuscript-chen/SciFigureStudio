# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Chinese university students, graduate researchers, and engineering teams preparing national innovation proposals (大创), NSFC grant applications, and top-tier conference/journal figures (Nature, IEEE, CVPR, NeurIPS) who need direct manual precision alongside zero-API local AI co-working.

## Product Purpose

Provide a local desktop and mobile PWA scientific figure studio (`科研图匠 · SciFigureStudio`) where users directly drag, recolor, swap semantically matched components, insert publication-grade vector diagrams, icons, formulas, and charts, co-edit live with local Antigravity AI, and export 600 DPI PNG and native editable PPTX files without external API keys.

## Positioning

Combines direct WYSIWYG vector editing (Figma/Keynote restraint and ergonomics) with strict same-type semantic component swapping and zero-API local AI live canvas co-working on real SVG figures.

## Operating Context

Runs locally on Windows (`127.0.0.1` loopback by default, optional `--lan` paired PWA mode for phones on the same Wi-Fi), opens any project folder containing `editable/*.svg`, and outputs publication-ready 600 DPI color/grayscale PNGs and audited native PPTX decks.

## Capabilities and Constraints

- Zero external API keys; all icon packs, scientific SVG illustrations, templates, 16-type charts, and matrix/cases math formulas render 100% offline.
- Never mutate user proposal source directories outside explicit project save actions; isolate memory/templates under `SCIFIGURE_MEMORY_DIR` during tests.
- Strict file-size discipline (Python modules <= 850 lines, JS modules <= 600 lines), zero `!important` and zero bare `z-index` in CSS.

## Brand Commitments

- Independent brand identity: `科研图匠 · SciFigureStudio`; zero cloned WPS naming or orange badge branding.
- User-confirmed aesthetic direction: Swiss-neutral minimal studio chrome (Figma / Keynote / Linear restraint: clean white panels, cool-neutral canvas backdrop, 1px hairline dividers, charcoal-ink primary controls, zero cheap blue borders or nested box-in-box cards).
- High-taste publication-grade assets only: real open-source designer icon packs (Lucide, IBM Carbon, Bioicons) and authentic Nature/IEEE/CVPR/NSFC multi-component diagram templates.

## Product Principles

1. The figure is the hero; tool chrome recedes into crisp monochrome neutrality.
2. Every icon, shape, text preset, and template must earn its slot on a real publication figure—zero novelty clipart.
3. Same-type swap preserves text, position, and layout semantics cleanly.
4. One-click 600 DPI PNG and native editable PPTX output must stay vector-clean with zero nested `<svg>` defects.
