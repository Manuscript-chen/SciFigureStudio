"""Unified Brand Icon & Android Adaptive/Splash Asset Generator for SciFigureStudio v4.0.

Uses the exact canonical top-bar brand mark from app/web/index.html:
  - Graphite squircle (#1E2630) with pure-white (#FFFFFF) isometric wireframe cube.

Renders crisp anti-aliased vector SVGs via headless Edge/Chromium at 1024x1024 and downsamples
with Lanczos into:
  - app/web/icon.svg, app/web/icon-512.png, app/web/icon-192.png
  - packaging/SciFigureStudio.ico (16/24/32/48/64/128/256px RGBA squircle)
  - mobile/android/app/src/main/res/mipmap-*/ic_launcher.png (squircle)
  - mobile/android/app/src/main/res/mipmap-*/ic_launcher_round.png (circular)
  - mobile/android/app/src/main/res/mipmap-*/ic_launcher_foreground.png (108dp safe-zone inset)
  - mobile/android/app/src/main/res/mipmap-anydpi-v26/ic_launcher*.xml & values/ic_launcher_background.xml
  - mobile/android/app/src/main/res/drawable/splash_logo.png & launch_background.xml
"""
from __future__ import annotations

import io
import pathlib
import sys

from PIL import Image

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_DIR = REPO_ROOT / "app"
WEB_DIR = APP_DIR / "web"
PKG_DIR = REPO_ROOT / "packaging"
ANDROID_RES = REPO_ROOT / "mobile" / "android" / "app" / "src" / "main" / "res"

# Exact canonical wireframe cube from app/web/index.html:34 scaled cleanly into 512x512 canvas
# Original viewBox 0..24: polygon(12,3 21,8.5 21,15.5 12,21 3,15.5 3,8.5 12,3), line(12,21->12,12), polyline(21,8.5 12,12 3,8.5)
CUBE_EMBLEM = """
  <g transform="translate(256 256) scale(13.2) translate(-12 -12)"
     fill="none" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
    <polygon points="12 3 21 8.5 21 15.5 12 21 3 15.5 3 8.5 12 3"/>
    <line x1="12" y1="21" x2="12" y2="12"/>
    <polyline points="21 8.5 12 12 3 8.5"/>
  </g>
"""

SQUIRCLE_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <rect x="20" y="20" width="472" height="472" rx="116" ry="116" fill="#1E2630"/>
  {CUBE_EMBLEM}
</svg>
"""

ROUND_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <circle cx="256" cy="256" r="236" fill="#1E2630"/>
  <g transform="translate(256 256) scale(0.92) translate(-256 -256)">
    {CUBE_EMBLEM}
  </g>
</svg>
"""

# Android 8+ Adaptive Icon foreground (108dp canvas, white cube strictly inside center 66dp safe zone!)
ADAPTIVE_FG_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <g transform="translate(256 256) scale(0.62) translate(-256 -256)">
    {CUBE_EMBLEM}
  </g>
</svg>
"""


def rasterize_svgs(svg_map: dict[str, str], size: int = 1024) -> dict[str, Image.Image]:
    exp_dir = str(APP_DIR / "exporters")
    if exp_dir not in sys.path:
        sys.path.insert(0, exp_dir)
    from browser_helper import launch_headless_chromium
    from playwright.sync_api import sync_playwright

    out: dict[str, Image.Image] = {}
    with sync_playwright() as p:
        browser = launch_headless_chromium(p)
        try:
            page = browser.new_page(viewport={"width": size, "height": size}, device_scale_factor=1)
            for key, svg_txt in svg_map.items():
                page.set_content(
                    f'<!DOCTYPE html><html><head><meta charset="utf-8">'
                    f'<style>html,body{{margin:0;padding:0;background:transparent;overflow:hidden;}}'
                    f'svg{{display:block;width:{size}px;height:{size}px;}}</style></head>'
                    f'<body>{svg_txt}</body></html>',
                    wait_until="load",
                )
                png_bytes = page.locator("svg").first.screenshot(type="png", omit_background=True)
                out[key] = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        finally:
            browser.close()
    return out


def write_android_adaptive_xmls() -> None:
    anydpi = ANDROID_RES / "mipmap-anydpi-v26"
    anydpi.mkdir(parents=True, exist_ok=True)
    adaptive_xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background"/>
    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
</adaptive-icon>
"""
    (anydpi / "ic_launcher.xml").write_text(adaptive_xml, encoding="utf-8")
    (anydpi / "ic_launcher_round.xml").write_text(adaptive_xml, encoding="utf-8")

    values = ANDROID_RES / "values"
    values.mkdir(parents=True, exist_ok=True)
    (values / "ic_launcher_background.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<resources>\n"
        '    <color name="ic_launcher_background">#1E2630</color>\n'
        '    <color name="splash_bg">#F6F7F9</color>\n'
        "</resources>\n",
        encoding="utf-8",
    )

    drawable = ANDROID_RES / "drawable"
    drawable.mkdir(parents=True, exist_ok=True)
    (drawable / "launch_background.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<layer-list xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <item android:drawable="@color/splash_bg"/>\n'
        '    <item android:gravity="center" android:width="104dp" android:height="104dp">\n'
        '        <bitmap android:gravity="fill" android:src="@drawable/splash_logo"/>\n'
        '    </item>\n'
        '</layer-list>\n',
        encoding="utf-8",
    )


def generate_all_brand_icons() -> None:
    print("Rendering canonical SciFigureStudio v4.0 wireframe-cube icons at 1024x1024 ...")
    imgs = rasterize_svgs(
        {
            "squircle": SQUIRCLE_SVG,
            "round": ROUND_SVG,
            "adaptive_fg": ADAPTIVE_FG_SVG,
        },
        size=1024,
    )

    (WEB_DIR / "icon.svg").write_text(SQUIRCLE_SVG.strip() + "\n", encoding="utf-8")
    imgs["squircle"].resize((512, 512), Image.Resampling.LANCZOS).save(WEB_DIR / "icon-512.png", format="PNG")
    imgs["squircle"].resize((192, 192), Image.Resampling.LANCZOS).save(WEB_DIR / "icon-192.png", format="PNG")

    ico_path = PKG_DIR / "SciFigureStudio.ico"
    ico_path.parent.mkdir(parents=True, exist_ok=True)
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    imgs["squircle"].save(ico_path, format="ICO", sizes=ico_sizes)
    print(f"  Generated Windows ICO: {ico_path} ({ico_path.stat().st_size} bytes)")

    legacy_sizes = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    fg_sizes = {
        "mipmap-mdpi": 108,
        "mipmap-hdpi": 162,
        "mipmap-xhdpi": 216,
        "mipmap-xxhdpi": 324,
        "mipmap-xxxhdpi": 432,
    }
    for folder, px in legacy_sizes.items():
        d = ANDROID_RES / folder
        d.mkdir(parents=True, exist_ok=True)
        imgs["squircle"].resize((px, px), Image.Resampling.LANCZOS).save(d / "ic_launcher.png", format="PNG")
        imgs["round"].resize((px, px), Image.Resampling.LANCZOS).save(d / "ic_launcher_round.png", format="PNG")
        fpx = fg_sizes[folder]
        imgs["adaptive_fg"].resize((fpx, fpx), Image.Resampling.LANCZOS).save(d / "ic_launcher_foreground.png", format="PNG")

    drawable = ANDROID_RES / "drawable"
    drawable.mkdir(parents=True, exist_ok=True)
    imgs["squircle"].resize((384, 384), Image.Resampling.LANCZOS).save(drawable / "splash_logo.png", format="PNG")
    write_android_adaptive_xmls()
    print("  Generated full Android squircle, round, adaptive v26 & splash assets.")


def main() -> int:
    generate_all_brand_icons()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
