#!/usr/bin/env python3
"""Playwright Multi-Viewport E2E & U1-U14 Visual/Craft Probes for SciFigureStudio v4.0."""
from __future__ import annotations

import pathlib
import re
import shutil
from typing import Callable, Dict, List, Tuple


def _assert_in_viewport(page, selector: str, vw: int, vh: int, label: str, errs: List[str]) -> None:
    box = page.evaluate(f"""() => {{
      const el = document.querySelector({selector!r});
      if (!el) return null;
      const r = el.getBoundingClientRect();
      return {{ left: r.left, top: r.top, right: r.right, bottom: r.bottom, w: r.width, h: r.height }};
    }}""")
    if not box or box["w"] <= 0 or box["h"] <= 0:
        errs.append(f"U13 {label} missing or collapsed ({selector})")
        return
    if box["left"] < -1 or box["top"] < -1 or box["right"] > vw + 1.5 or box["bottom"] > vh + 1.5:
        errs.append(f"U13 {label} clipped outside viewport {vw}x{vh}: {box}")


def run_playwright_probes(
    srv_url: str,
    fig_id: str,
    iso_mem: pathlib.Path,
    screenshots_dir: pathlib.Path | None,
    http_req: Callable,
) -> Tuple[List[str], Dict[str, object]]:
    from playwright.sync_api import sync_playwright

    errs: List[str] = []
    info: Dict[str, object] = {}
    if screenshots_dir is not None:
        screenshots_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            # --- 1. Desktop 1440x900 (Direction A Light Gallery + Dark Studio + U1-U14) ---
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            console_errs: List[str] = []
            page_errs: List[str] = []
            failed_reqs: List[str] = []
            page.on("console", lambda m: console_errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errs.append(str(e)))
            page.on("response", lambda r: failed_reqs.append(f"{r.status} {r.url}") if r.status >= 400 else None)

            page.goto(srv_url, wait_until="networkidle")
            page.wait_for_selector("#mainSvg .svg-atom", state="visible", timeout=10000)
            page.wait_for_timeout(260)

            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_main.png"))

            # U1 & Canvas Hero Area >= 68% + Floating Dock Single-Row & Zero Overlap with Zoom HUD
            layout_chk = page.evaluate("""() => {
              const stage = document.getElementById('canvasStage').getBoundingClientRect();
              const dock = document.getElementById('floatingDock').getBoundingClientRect();
              const zoom = document.querySelector('.canvas-zoom-hud').getBoundingClientRect();
              const tools = [...document.querySelectorAll('#floatingDock .dock-tool')];
              const wrapped = tools.filter(b => b.getBoundingClientRect().height > 44).length;
              const overlapDockZoom = !(dock.right + 4 <= zoom.left || dock.left >= zoom.right + 4 || dock.bottom <= zoom.top || dock.top >= zoom.bottom);
              return {
                ov: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                stageRatio: (stage.width * stage.height) / (1440 * 900),
                wrapped,
                overlapDockZoom,
                dockRight: dock.right,
                zoomLeft: zoom.left,
              };
            }""")
            info["desktop_stage_ratio"] = round(layout_chk["stageRatio"], 3)
            if layout_chk["ov"] > 0:
                errs.append(f"U1 desktop 1440 horizontal overflow: +{layout_chk['ov']}px")
            if layout_chk["stageRatio"] < 0.60:
                errs.append(f"Direction A canvas area {layout_chk['stageRatio']:.3f} < 0.60 (with default-open left rail)")
            if layout_chk["wrapped"] > 0:
                errs.append(f"Floating dock had {layout_chk['wrapped']} wrapped tool buttons")
            if layout_chk["overlapDockZoom"]:
                errs.append(f"Floating dock overlapped zoom HUD: dockRight={layout_chk['dockRight']:.1f}, zoomLeft={layout_chk['zoomLeft']:.1f}")

            idle_vis = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('.is-hidden').forEach(el => {
                if (getComputedStyle(el).display !== 'none') bad.push(el.id || el.className);
              });
              return bad;
            }""")
            if idle_vis:
                errs.append(f"Utility .is-hidden overridden on elements: {idle_vis[:5]}")

            # U2: No visible labeled button with duplicate native title
            u2_hits = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('button[title]').forEach(b => {
                const st = getComputedStyle(b);
                if (st.display === 'none' || st.visibility === 'hidden') return;
                const txt = (b.innerText || '').trim();
                if (txt.length >= 2 && !/^[+−✕×·]+$/.test(txt)) bad.push(b.id || txt);
              });
              return bad;
            }""")
            if u2_hits:
                errs.append(f"U2 duplicate native title on labeled buttons: {u2_hits}")

            # U3: ZERO native <select> elements anywhere in DOM + ZERO visible native checkboxes
            u3_chk = page.evaluate("""() => ({
              selectCount: document.querySelectorAll('select').length,
              rawCheckCount: [...document.querySelectorAll('input[type="checkbox"]')].filter(c => {
                const st = getComputedStyle(c);
                return st.display !== 'none' && parseFloat(st.opacity) > 0.05;
              }).length,
            })""")
            if u3_chk["selectCount"] > 0 or u3_chk["rawCheckCount"] > 0:
                errs.append(f"U3 native unstyled controls leaked: {u3_chk}")

            # Left Rail default-open on first desktop visit (Item 7 & 12), toggleable cleanly
            page.wait_for_selector("#wpsLeftPane .slide-item", state="visible", timeout=4000)
            if "0项" in (page.locator("#wpsLeftPane").inner_text() or ""):
                errs.append("Left slide thumbnail pane showed 0项 instead of real block counts")
            page.click("#btnToggleLeftPane")
            page.wait_for_timeout(120)
            collapsed_ratio = page.evaluate("""() => {
              const s = document.getElementById('canvasStage').getBoundingClientRect();
              return (s.width * s.height) / (1440 * 900);
            }""")
            if collapsed_ratio < 0.72:
                errs.append(f"Collapsed-left canvas area {collapsed_ratio:.3f} < 0.72")

            # Dark Studio Shell toggle (Paper artboard must remain crisp white #ffffff!)
            page.click("#btnThemeToggle")
            page.wait_for_timeout(160)
            dark_chk = page.evaluate("""() => ({
              theme: document.documentElement.getAttribute('data-theme'),
              artBg: getComputedStyle(document.getElementById('artboard')).backgroundColor,
            })""")
            if dark_chk["theme"] != "dark" or dark_chk["artBg"] != "rgb(255, 255, 255)":
                errs.append(f"Dark studio shell check failed (paper must stay white): {dark_chk}")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_dark.png"))
            page.click("#btnOpenSettings")
            page.wait_for_selector("#settingsModal.open", state="visible", timeout=4000)
            page.wait_for_timeout(220)
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_dark_settings.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(140)
            page.click("#btnThemeToggle")
            page.wait_for_timeout(140)

            # U4 + U13: Anchored Dock & Header Popovers (Shapes, Textbox/WordArt, Connectors, Align, Export)
            for btn_id, menu_id in [
                ("btnShapeTool", "shapeMenu"),
                ("btnTextboxMenu", "textboxMenu"),
                ("btnConnTool", "connMenu"),
                ("btnAlignMenu", "alignMenu"),
                ("btnExportMenu", "exportMenu"),
            ]:
                page.click(f"#{btn_id}")
                page.wait_for_selector(f"#{menu_id}.open", state="visible", timeout=4000)
                page.wait_for_timeout(160)
                _assert_in_viewport(page, f"#{menu_id}", 1440, 900, menu_id, errs)

                if btn_id == "btnShapeTool":
                    total_shapes = page.locator("#shapeGalleryHost .sh-cell").count()
                    sa_count = page.locator("#smartArtHost .sa-btn").count()
                    if total_shapes < 75 or sa_count < 6:
                        errs.append(f"U13 Shapes popover expected >=75 shapes & >=6 SmartArt, got {total_shapes}/{sa_count}")
                    # Verify clicking a category pill keeps #shapeMenu open (regression guard for P01 bug!)
                    page.locator('#shapeCatPills [data-shcat]:not([data-shcat="all"])').first.click()
                    page.wait_for_timeout(100)
                    if not page.locator("#shapeMenu.open").count():
                        errs.append("U13 clicking category pill inside #shapeMenu closed the popover")
                    page.click('#shapeCatPills [data-shcat="all"]')
                    page.wait_for_timeout(80)
                    # Verify search filter includes block arrows (>= 10 matches for 箭头)
                    page.fill("#shapeSearchInp", "箭头")
                    page.wait_for_timeout(100)
                    filtered_cnt = page.locator("#shapeGalleryHost .sh-cell").count()
                    page.fill("#shapeSearchInp", "")
                    page.wait_for_timeout(100)
                    if filtered_cnt < 10 or filtered_cnt >= total_shapes:
                        errs.append(f"U13 Shape search for 箭头 expected >=10 (incl. block arrows), got {filtered_cnt} of {total_shapes}")
                    if screenshots_dir:
                        page.screenshot(path=str(screenshots_dir / "desktop_1440_shape_open.png"))
                elif btn_id == "btnTextboxMenu":
                    if page.locator("#wordArtPresetGrid .wa-card").count() < 10:
                        errs.append("U13 Textbox popover missing >=10 Academic Titles")
                    if screenshots_dir:
                        page.screenshot(path=str(screenshots_dir / "desktop_1440_textbox_wordart.png"))

                st_chev = page.evaluate(f"""() => {{
                  const b = document.getElementById('{btn_id}');
                  const ch = b.querySelector('svg.chev');
                  return {{ exp: b.getAttribute('aria-expanded'), tf: ch ? getComputedStyle(ch).transform : 'MISSING' }};
                }}""")
                if st_chev["exp"] != "true" or st_chev["tf"] in ("none", "MISSING"):
                    errs.append(f"U4 chevron rotation failed for {btn_id}: {st_chev}")
                page.keyboard.press("Escape")
                page.wait_for_timeout(140)

            # Direct Drag-to-Create Custom Textbox on Canvas
            page.click("#btnTextboxMenu")
            page.wait_for_selector("#textboxMenu.open", state="visible", timeout=3000)
            page.click("#btnDrawCustomTextbox")
            page.wait_for_timeout(100)
            art_box = page.locator("#mainSvg").bounding_box()
            if art_box:
                x0 = art_box["x"] + art_box["width"] * 0.25
                y0 = art_box["y"] + art_box["height"] * 0.25
                page.mouse.move(x0, y0)
                page.mouse.down()
                page.mouse.move(x0 + 160, y0 + 52, steps=6)
                page.mouse.up()
                page.wait_for_timeout(180)
                page.keyboard.press("Escape")
                page.wait_for_timeout(120)
                if page.locator('#mainSvg [data-bid^="add_txt_"]').count() < 1:
                    errs.append("Direct drag-to-create custom textbox failed")

            # U13: Curated Scientific Icon Studio (Default 常用 + 全部素材库 Bioicons/Lucide/Specimens)
            page.click("#btnIconStudio")
            page.wait_for_selector("#iconModal.open", state="visible", timeout=4000)
            page.wait_for_selector("#iconGridHost .ic-tile", state="visible", timeout=5000)
            if page.locator("#iconGridHost .ic-tile").count() < 30:
                errs.append("U13 Curated featured icons gallery rendered too few items")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_icon_studio.png"))
            page.click('[data-icmode="all_lib"]')
            page.wait_for_selector('[data-icsub="lucide"]', state="visible", timeout=4000)
            page.click('[data-icsub="lucide"]')
            page.wait_for_selector('.ic-tab[data-iccat="ai"]', state="visible", timeout=4000)
            page.click('.ic-tab[data-iccat="ai"]')
            page.wait_for_timeout(120)
            if page.locator("#iconGridHost .ic-tile").count() < 20:
                errs.append("U13 Lucide AI category rendered too few icons")
            page.click('[data-icsub="bio"]')
            page.wait_for_selector("#iconGridHost .bio-tile", state="visible", timeout=4000)
            tint_disp = page.evaluate("() => getComputedStyle(document.getElementById('iconTintWrap')).display")
            if tint_disp != "none":
                errs.append(f"U13 #iconTintWrap should be hidden in Bioicons mode, got display={tint_disp}")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_bioicons.png"))
            page.locator("#iconGridHost .bio-tile").first.click()
            page.wait_for_timeout(180)
            if page.locator('#mainSvg [data-bid^="add_bi_"]').count() < 1:
                errs.append("Inserting Bioicons colored SVG onto canvas failed")

            # BUG-022/024: Render ALL shapes & connectors in FULL_SHAPE_SECTIONS
            all_sh_res = page.evaluate("""async () => {
              const { FULL_SHAPE_SECTIONS } = await import('/js/shapes-extended.js');
              const { renderShapeMarkup, renderConnectorMarkup } = await import('/js/svg-shapes.js');
              const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
              svg.setAttribute('viewBox', '0 0 200 120');
              svg.style.cssText = 'position:fixed;left:-9999px;top:-9999px;width:200px;height:120px;';
              document.body.appendChild(svg);
              const bad = [];
              let count = 0;
              for (const sec of FULL_SHAPE_SECTIONS) {
                for (const it of sec.items) {
                  count++;
                  try {
                    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
                    if (sec.kind === 'connector') {
                      const base = it.conn === 'bi_arrow' || it.conn === 'dashed_arrow' ? 'straight' : it.conn;
                      g.innerHTML = renderConnectorMarkup(svg, {
                        id: 'pf_' + it.id, connStyle: base, x: 12, y: 90, x2: 180, y2: 24,
                        colorHex: '#1e3a5f', strokeWidth: 2,
                        strokeDash: it.dash || (it.conn === 'dashed_arrow' ? '6,4' : 'none'),
                        startMarker: it.startM || (it.conn === 'bi_arrow' ? 'arrow' : 'none'),
                        endMarker: it.endM ?? 'arrow',
                      });
                    } else {
                      g.innerHTML = renderShapeMarkup(svg, {
                        id: 'pf_' + it.id, shapeType: it.id, x: 16, y: 16, w: 140, h: 76,
                        fillMode: 'solid', fillHex: '#1e3a5f', fillOpacity: 0.16,
                        strokeMode: 'solid', strokeHex: '#1e3a5f', strokeWidth: 1.6,
                        strokeDash: it.id === 'dashed_frame' ? '6,4' : 'none', rx: 6, subfigLabel: '(b)',
                      });
                    }
                    svg.appendChild(g);
                    const bb = g.getBBox();
                    g.remove();
                    if (!(bb.width > 1 && bb.height > 1)) bad.push(it.id + ':empty_bbox');
                  } catch (e) { bad.push(it.id + ':' + String(e)); }
                }
              }
              svg.remove();
              return { count, bad };
            }""")
            if all_sh_res["bad"] or all_sh_res["count"] < 85:
                errs.append(f"Shape render audit failed ({all_sh_res['count']} tested): {all_sh_res['bad'][:5]}")

            # U13: Template Studio (18 visual templates + save/delete custom + blank canvas apply)
            page.click("#btnTemplateStudio")
            page.wait_for_selector("#templateModal.open", state="visible", timeout=4000)
            page.wait_for_selector("#tplGridHost .tpl-card", state="visible", timeout=5000)
            if page.locator("#tplGridHost .tpl-card").count() < 18:
                errs.append("U13 Template studio expected >= 18 visual templates")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_template_studio.png"))
            page.click("#btnShowSaveTpl")
            page.wait_for_selector("#saveLibraryModal.open", state="visible", timeout=4000)
            page.fill("#saveLibNameInp", "自动验收自定义模板")
            page.click("#btnSaveLibConfirm")
            page.wait_for_selector("#saveLibraryModal.open", state="hidden", timeout=4000)
            page.wait_for_selector('[data-apply-utpl]', state="visible", timeout=4000)
            page.locator('[data-del-utpl]').first.click()
            page.wait_for_timeout(180)
            page.click('.ic-tab[data-tcat="all"]')
            tabs_before = page.locator("#wpsDocTabs .doc-tab").count()
            page.locator('[data-apply-btpl]').first.click()
            page.wait_for_timeout(320)
            tabs_after = page.locator("#wpsDocTabs .doc-tab").count()
            if tabs_after != tabs_before + 1 or page.locator('#mainSvg [data-bid^="add_tpl_"]').count() < 12:
                errs.append(f"Template apply on blank canvas failed: tabs {tabs_before}->{tabs_after}")
            if screenshots_dir:
                page.click("#canvasStage", position={"x": 20, "y": 20})
                page.wait_for_timeout(120)
                page.screenshot(path=str(screenshots_dir / "desktop_1440_template_applied.png"))
            page.locator("#wpsDocTabs .doc-tab").first.click()
            page.wait_for_timeout(240)

            # U13: Math Modal (Empty on new + numeric font size + Matrix preset)
            page.click("#btnMathTool")
            page.wait_for_selector("#mathModal.open", state="visible", timeout=4000)
            if page.locator("#mathModal select").count() > 0:
                errs.append("U3/U13 Math modal still contains native <select>")
            if (page.locator("#mathInput").input_value() or "").strip() != "":
                errs.append("Item 9: New math formula modal should start with an empty input")
            page.click('.math-tab[data-mgrp="matrix"]')
            page.click('#mathPresetBar [data-preset*="pmatrix"]')
            page.wait_for_function("() => !document.getElementById('btnMathConfirm').disabled && Boolean(document.querySelector('#mathPreviewBox svg use'))", timeout=8000)
            page.wait_for_timeout(120)
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_math_modal.png"))
            page.click("#btnMathConfirm")
            page.wait_for_timeout(160)
            if page.locator('#mainSvg [data-bid^="add_math_"]').count() < 1:
                errs.append("Math formula was not inserted onto canvas")

            # U13: 38-Type Scientific Chart Studio (Custom Palette Dropdown + Interactive Spreadsheet <-> CSV Sync!)
            page.click("#btnChartTool")
            page.wait_for_selector("#chartModal.open", state="visible", timeout=5000)
            page.wait_for_selector("#chartPreviewBox svg path", state="visible", timeout=10000)
            if page.locator("#chartModal select").count() > 0:
                errs.append("U3/U13 Chart modal still contains native <select>")
            if page.locator("#chartCatSidebar .ch-cat-btn").count() < 9:
                errs.append("Chart modal missing ModelViz categories")
            # Verify interactive spreadsheet editor syncs live to CSV with valid numeric edit
            sheet_inp = page.locator("#chartSheetWrap table tbody input").first
            sheet_inp.wait_for(state="visible", timeout=3000)
            sheet_inp.fill("14.8")
            page.wait_for_timeout(120)
            if "14.8" not in page.locator("#chartCsvInp").input_value():
                errs.append("U13 Chart interactive spreadsheet did not sync back to CSV")
            # Verify custom palette dropdown opens cleanly
            page.click("#chartPaletteSel")
            page.wait_for_selector("#chartPaletteSelMenu.open", state="visible", timeout=3000)
            page.click('#chartPaletteSelMenu [data-opt-val="okabe_ito"]')
            page.wait_for_selector("#chartPreviewBox svg path", state="visible", timeout=8000)
            page.wait_for_timeout(180)
            page.fill("#chartGoalInp", "比较分布与显著性差异，不要三维不要饼图")
            page.click("#btnChartRec")
            page.wait_for_selector("#chartRecBar .ch-rec-chip", state="visible", timeout=4000)
            rec_ids = page.evaluate("() => [...document.querySelectorAll('#chartRecBar .ch-rec-chip')].map(b => b.dataset.recId)")
            if not rec_ids or any(r in ("surface_3d", "waterfall_3d", "pie", "pie_donut") for r in rec_ids):
                errs.append(f"Smart recommender failed negative exclusion: {rec_ids}")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_chart_modal.png"))
            page.click("#btnChartConfirm")
            page.wait_for_timeout(200)
            if page.locator('#mainSvg [data-bid^="add_chart_"]').count() < 1:
                errs.append("Scientific chart was not inserted onto canvas")
            # Zero nested <svg> regression guard across formulas AND charts!
            nested_svgs = page.locator("#mainSvg svg").count()
            if nested_svgs != 0:
                errs.append(f"BUG-013/T05-2 regression: found {nested_svgs} nested <svg> elements inside #mainSvg")

            # Explicit Pick Mode & Multi-line Inline Editor tag verification (Ticket 05)
            if page.evaluate("() => document.getElementById('inlineEditor')?.tagName") != "TEXTAREA":
                errs.append("Ticket 05 #4a: #inlineEditor must be a multi-line TEXTAREA")
            page.click("#btnPickMode")
            page.wait_for_selector("#pickBar.show", state="visible", timeout=3000)
            page.click('#pickBar [data-pick-act="done"]')
            page.wait_for_timeout(100)

            # SCI-6: Dedicated Multi-Panel Composer Modal (2x2 true container panels with auto a-d labels on fresh canvas)
            tabs_pre_grid = page.locator("#wpsDocTabs .doc-tab").count()
            page.click("#btnLayoutStudio")
            page.wait_for_selector("#layoutModal.open", state="visible", timeout=3000)
            page.click('#layoutModal [data-ly-preset="grid_2x2"]')
            page.click("#btnLyApplyNew")
            page.wait_for_timeout(320)
            page.click("#btnCloseLayout")
            page.wait_for_timeout(120)
            panel_boxes = page.locator('#mainSvg [data-bid^="add_panel_box_"]').count()
            panel_lbls = page.locator('#mainSvg [data-bid^="add_panel_lbl_"]').count()
            if page.locator("#wpsDocTabs .doc-tab").count() != tabs_pre_grid + 1 or panel_boxes != 4 or panel_lbls != 4:
                errs.append(f"SCI-6 composite 2x2 grid failed: boxes={panel_boxes}, labels={panel_lbls}")
            page.locator("#wpsDocTabs .doc-tab").first.click()
            page.wait_for_timeout(220)

            # U14: 4-Tab Instant-Save Settings Modal (Canvas / Vision / AI / Mobile & Shortcuts)
            page.click("#btnOpenSettings")
            page.wait_for_selector("#settingsModal.open", state="visible", timeout=4000)
            page.wait_for_timeout(240)
            if page.locator("#settingsModal .set-nav-btn").count() != 4:
                errs.append("U14 Settings modal expected 4 left nav tabs")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_settings_canvas.png"))
            page.click('[data-settab="vision"]')
            page.click('[data-vmode="deuteranopia"]')
            page.wait_for_timeout(100)
            if page.locator('#artboard[data-vision="deuteranopia"]').count() != 1:
                errs.append("Colorblind vision simulator failed")
            page.click('[data-vmode="normal"]')
            page.click('[data-settab="ai"]')
            page.click("#aiContextDetails summary")
            page.wait_for_timeout(260)
            if "studio_tools.py" not in page.locator("#aiContextPreview").inner_text():
                errs.append("Q3 AI context preview in Settings did not populate real prompt")
            if "元件 0 个" in page.locator("#aiTechMeta").inner_text():
                errs.append(f"AI context metadata showed 0 blocks: {page.locator('#aiTechMeta').inner_text()}")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_settings_ai.png"))
            page.click('[data-settab="mobile"]')
            page.wait_for_timeout(80)
            page.keyboard.press("Escape")
            page.wait_for_timeout(140)

            # Color Studio Popover
            page.keyboard.press("Escape")
            page.wait_for_timeout(100)
            page.click("#btnSideBgHex")
            page.wait_for_selector("#colorStudioPop.open", state="visible", timeout=4000)
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_color_studio.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(120)

            # U7 Tab jitter <= 1.5px + First-Class Same-Type Swap on Original SVG Text & 3D Assets
            b0 = page.locator('[data-stab="props"]').bounding_box()
            page.click('[data-stab="swap"]')
            page.wait_for_timeout(80)
            b1 = page.locator('[data-stab="props"]').bounding_box()
            page.click('[data-stab="props"]')
            page.wait_for_timeout(80)
            jitter = max(abs(b1["x"] - b0["x"]), abs(b1["y"] - b0["y"]))
            if jitter > 1.5:
                errs.append(f"U7 tab layout jitter {jitter:.2f}px > 1.5px")
            info["tab_jitter_px"] = round(jitter, 2)

            # Original SVG Text Swap must render real box <rect> behind text!
            orig_txt_swap = page.evaluate("""async () => {
              const { APP, undo } = await import('/js/state.js');
              const { renderSidebar } = await import('/js/inspector.js');
              const fig = APP.payload.figures.find(f => f.id === APP.figId) || APP.payload.figures[0];
              const tb = (fig.blocks || []).find(b => b.kind === 'text');
              if (!tb) return { skipped: true };
              APP.selectedIds = [tb.id];
              APP.sideTab = 'swap';
              renderSidebar();
              await new Promise(r => setTimeout(r, 120));
              document.querySelector('#sideBody [data-swap-tb="tb_card"]')?.click();
              await new Promise(r => setTimeout(r, 120));
              const hasRect = Boolean(document.querySelector(`#mainSvg .svg-atom[data-bid="${tb.id}"] rect`));
              undo();
              await new Promise(r => setTimeout(r, 80));
              return { skipped: false, hasRect };
            }""")
            if not orig_txt_swap.get("skipped") and not orig_txt_swap.get("hasRect"):
                errs.append("Same-Type Swap on original SVG text did not render real background <rect>")

            # BUG-023: 3D Asset Same-Type Swap preview check
            swap_3d = page.evaluate("""async () => {
              const { APP } = await import('/js/state.js');
              const { renderSidebar } = await import('/js/inspector.js');
              const fig = APP.payload.figures.find(f => f.id === APP.figId) || APP.payload.figures[0];
              const blk = (fig.blocks || []).find(b => b.kind === 'asset3d');
              if (!blk) return { skipped: true };
              APP.selectedIds = [blk.id];
              APP.sideTab = 'swap';
              renderSidebar();
              await new Promise(r => setTimeout(r, 240));
              const cards = document.querySelectorAll('#sideBody .swap-card[data-sw-aid]').length;
              const empty = [...document.querySelectorAll('#sideBody .swap-card[data-sw-aid] .swap-thumb')].filter(t => !t.querySelector('img, svg')).length;
              return { skipped: false, cards, empty };
            }""")
            if not swap_3d.get("skipped") and (swap_3d["cards"] < 1 or swap_3d["empty"] > 0):
                errs.append(f"3D Same-Type Swap preview broken: {swap_3d}")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_same_type_swap.png"))
            page.click('[data-stab="props"]')
            page.wait_for_timeout(100)

            # Text Inspector & IME Safety
            text_atoms = page.locator("#mainSvg .svg-atom.kind-text")
            if text_atoms.count() > 0:
                text_atoms.first.click(force=True)
                page.wait_for_selector("#propText", state="visible", timeout=4000)
                if page.locator("#rightInspector select").count() > 0:
                    errs.append("U3 Text inspector still contains native <select>")
                if screenshots_dir:
                    page.screenshot(path=str(screenshots_dir / "desktop_1440_text_inspector.png"))
                text_atoms.first.dblclick(force=True)
                page.wait_for_timeout(80)
                ime_ok = page.evaluate("""() => {
                  const inp = document.getElementById('inlineEditor');
                  if (inp.style.display !== 'block') return false;
                  inp.dispatchEvent(new CompositionEvent('compositionstart', { data: 'zhong' }));
                  inp.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
                  const openDuring = inp.style.display === 'block';
                  inp.dispatchEvent(new CompositionEvent('compositionend', { data: '中文' }));
                  inp.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
                  return openDuring && inp.style.display === 'none';
                }""")
                if not ime_ok:
                    errs.append("U8 IME Enter safety failed on inline editor")

            # U13: AI Co-Working Split Pane (Zero Canvas Overlap!) + Reload Persistence + Wide Focus Mode
            for _ in range(6):
                page.click("#btnToggleAiDrawer")
                page.wait_for_timeout(35)
            page.wait_for_timeout(180)
            if page.locator("#aiDrawer.open").count() != 0:
                errs.append("Spam-click state mismatch on #aiDrawer")

            page.click("#btnToggleAiDrawer")
            page.wait_for_selector("#aiDrawer.open", state="visible", timeout=4000)
            page.wait_for_timeout(160)
            split_geom = page.evaluate("""() => {
              const st = document.getElementById('canvasStage').getBoundingClientRect();
              const dr = document.getElementById('aiDrawer').getBoundingClientRect();
              const ri = getComputedStyle(document.getElementById('rightInspector')).display;
              return { stageW: st.width, stageRight: st.right, drawerLeft: dr.left, drawerW: dr.width, inspDisplay: ri };
            }""")
            if split_geom["drawerW"] < 280 or split_geom["stageRight"] > split_geom["drawerLeft"] + 2 or split_geom["inspDisplay"] != "none" or split_geom["stageW"] < 1000:
                errs.append(f"U13 AI drawer split / inspector mutual exclusion failed: {split_geom}")
            if page.locator("#aiSplitInspectorDock:not(.is-hidden)").count() != 1:
                errs.append("UX-1 wide-screen simultaneous property & lock split dock did not render inside #aiDrawer")

            # Open distilled on-demand quick tools popover & run quick fix
            page.click("#btnAiToolsMenu")
            page.wait_for_selector("#aiToolsMenu.open", state="visible", timeout=3000)
            page.click('#aiToolsMenu [data-qaction="fix_punct"]')
            page.wait_for_selector("#aiChatFeed .chat-msg", state="visible", timeout=5000)
            page.wait_for_timeout(240)
            if page.locator("#aiChatFeed .chat-msg").count() < 2:
                errs.append("AI Chat did not render user + assistant bubbles")
            # Open unified tier-free composer Model & Effort popover, verify persistence & Settings sync
            page.click("#aiModelPopoverBtn")
            page.wait_for_selector("#aiModelPopover.open", state="visible", timeout=3000)
            page.click('#aiModelDropHost [data-pick-model="claude-opus-5-5"]')
            page.wait_for_timeout(160)
            page.click('#aiEffortSeg [data-ai-effort="high"]')
            page.wait_for_timeout(180)
            if "Claude Opus 5.5" not in (page.locator("#aiModelBtnLabel").inner_text() or ""):
                errs.append("AI composer model label did not update after selecting model")
            page.keyboard.press("Escape")
            page.wait_for_timeout(120)
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_ai_split.png"))

            # Wide Focus Mode + Live Miniature Figure Preview
            page.click("#btnAiWideToggle")
            page.wait_for_selector("#aiDrawer.is-wide", state="visible", timeout=3000)
            page.wait_for_selector("#aiWideThumbHost img", state="visible", timeout=3000)
            page.wait_for_timeout(160)
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_ai_wide.png"))
            page.click("#btnAiWideToggle")
            page.wait_for_timeout(160)

            # Verify AI Chat History & Antigravity Model/Effort Survive Full Page Reload!
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#mainSvg .svg-atom", state="visible", timeout=10000)
            page.click("#btnToggleAiDrawer")
            page.wait_for_selector("#aiDrawer.open", state="visible", timeout=4000)
            if page.locator("#aiChatFeed .chat-msg").count() < 2:
                errs.append("AI chat history did not persist across page reload")
            if "Claude Opus 5.5" not in (page.locator("#aiModelBtnLabel").inner_text() or "") or page.locator("#setAiModelDropBtn").get_attribute("data-value") != "claude-opus-5-5":
                errs.append("Antigravity model preference did not persist or sync with Settings after reload")
            page.keyboard.press("Escape")
            page.wait_for_timeout(140)

            # U6: No raw dev jargon or cloned WPS text
            u6_text = page.evaluate("() => document.body.innerText")
            for banned in ("agy.exe", "scene.json", "紫色 AI", "WPS 公式", "WPS AI"):
                if banned in u6_text:
                    errs.append(f"U6 banned text leaked into UI: {banned}")

            # 600 DPI PNG + Native PPTX Export
            page.click("#btnExportMenu")
            page.wait_for_selector("#exportMenu.open", state="visible", timeout=3000)
            page.click("#miPubPng")
            try:
                page.wait_for_selector("#reviewModal.open", state="visible", timeout=25000)
            except Exception as exc:
                toast_txt = page.locator("#toast").inner_text()
                raise RuntimeError(f"miPubPng timeout: toast={toast_txt!r} failed_reqs={failed_reqs[-3:]} console={console_errs[-3:]} page_errs={page_errs[-3:]}") from exc
            if "600 DPI" not in page.locator("#reviewBody").inner_text():
                errs.append("600 DPI export modal missing output paths")
            page.click("#btnSkipLearn")
            page.wait_for_timeout(180)

            page.click("#btnExportMenu")
            page.wait_for_selector("#exportMenu.open", state="visible", timeout=3000)
            page.click("#miPubPdf")
            page.wait_for_selector("#reviewModal.open", state="visible", timeout=20000)
            if "PDF" not in page.locator("#reviewBody").inner_text():
                errs.append("Pure-vector PDF export modal missing output info")
            page.click("#btnSkipLearn")
            page.wait_for_timeout(160)

            page.click("#btnExportMenu")
            page.wait_for_selector("#exportMenu.open", state="visible", timeout=3000)
            page.click("#miPubPptx")
            page.wait_for_selector("#reviewModal.open", state="visible", timeout=25000)
            if "校验错误：0" not in page.locator("#reviewBody").inner_text():
                errs.append("Native PPTX export had audit errors")
            page.keyboard.press("Escape")

            if console_errs:
                errs.append(f"Desktop console errors: {console_errs}")
            if page_errs:
                errs.append(f"Desktop uncaught page errors: {page_errs}")
            if failed_reqs:
                errs.append(f"Desktop failed HTTP requests: {failed_reqs}")
            ctx.close()

            # --- 2. Medium Desktop 1024x768 ---
            ctx_m = browser.new_context(viewport={"width": 1024, "height": 768})
            page_m = ctx_m.new_page()
            page_m.goto(srv_url, wait_until="networkidle")
            page_m.wait_for_selector("#mainSvg .svg-atom", state="visible", timeout=10000)
            page_m.wait_for_timeout(200)
            ov_m = page_m.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            if ov_m > 0:
                errs.append(f"U1 medium 1024 horizontal overflow: +{ov_m}px")
            if screenshots_dir:
                page_m.screenshot(path=str(screenshots_dir / "medium_1024.png"))
            ctx_m.close()

            # --- 3. Mobile 390x844 (Touch Companion, U9, U14 Mobile Settings) ---
            ctx_mob = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
            page_mob = ctx_mob.new_page()
            mob_errs: List[str] = []
            page_mob.on("pageerror", lambda e: mob_errs.append(str(e)))
            page_mob.goto(srv_url, wait_until="networkidle")
            page_mob.wait_for_selector("#mainSvg .svg-atom", state="visible", timeout=10000)
            page_mob.wait_for_timeout(240)

            ov_mob = page_mob.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            if ov_mob > 0:
                errs.append(f"U1 mobile 390 horizontal overflow: +{ov_mob}px")

            dock_chk = page_mob.evaluate("""() => {
              const dock = document.getElementById('mobileDock');
              const stage = document.getElementById('canvasStage');
              const btns = [...dock.querySelectorAll('.dock-btn')];
              return {
                vis: getComputedStyle(dock).display !== 'none',
                cnt: btns.length,
                minH: Math.min(...btns.map(b => b.getBoundingClientRect().height)),
                stageH: stage.getBoundingClientRect().height,
                selCnt: document.querySelectorAll('select').length,
              };
            }""")
            if not dock_chk["vis"] or dock_chk["cnt"] != 7 or dock_chk["minH"] < 44 or dock_chk["stageH"] < 460 or dock_chk["selCnt"] > 0:
                errs.append(f"U9 mobile dock or stage check failed: {dock_chk}")
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_main.png"))

            # Verify ALL editable inputs on mobile >= 16px (incl. Color Studio #csHexInp & AI composer!)
            small_inps = page_mob.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('input[type="text"], input[type="number"], input[type="search"], textarea').forEach(el => {
                const fs = parseFloat(getComputedStyle(el).fontSize);
                if (fs < 15.9) bad.push((el.id || el.className) + ':' + fs.toFixed(1));
              });
              return bad;
            }""")
            if small_inps:
                errs.append(f"U9 mobile inputs < 16px: {small_inps}")

            # Mobile Shapes, Settings (U14), Bottom Sheet, and AI Drawer
            page_mob.click("#mBtnShape")
            page_mob.wait_for_selector("#shapeMenu.open", state="visible", timeout=4000)
            page_mob.wait_for_timeout(260)
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_shapes.png"))
            page_mob.keyboard.press("Escape")
            page_mob.wait_for_timeout(160)

            page_mob.click("#btnOpenSettings")
            page_mob.wait_for_selector("#settingsModal.open", state="visible", timeout=4000)
            page_mob.wait_for_timeout(260)
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_settings.png"))
            page_mob.keyboard.press("Escape")
            page_mob.wait_for_timeout(160)

            page_mob.click("#mBtnSheet")
            page_mob.wait_for_selector("#workspaceGrid.mobile-sheet-open", timeout=3000)
            page_mob.wait_for_timeout(200)
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_sheet_open.png"))
            page_mob.click("#mBtnSheet")
            page_mob.wait_for_timeout(160)

            page_mob.click("#btnToggleAiDrawer")
            page_mob.wait_for_selector("#aiDrawer.open", state="visible", timeout=4000)
            page_mob.wait_for_timeout(200)
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_ai_drawer.png"))

            if mob_errs:
                errs.append(f"Mobile uncaught page errors: {mob_errs}")
            ctx_mob.close()
        finally:
            browser.close()

    info["iso_memory_files"] = [f.name for f in iso_mem.glob("*.json")]
    return errs, info
